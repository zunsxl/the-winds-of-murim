#pragma once

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING
#include "Async/Async.h"
#include "Core/MurimConstants.h"
#include "HAL/PlatformFile.h"
#include "HAL/PlatformFileManager.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"

// One metadata-enabled motion take. Only compression leaves the game thread, and each job owns its pixels.
// The game thread publishes every PNG and then its sidecar in request order, whichever encode finishes first.
// The first failure stops publication for the rest of the take, so a gap can never sit between good frames.
class FMurimMotionPngQueue
{
public:
	static constexpr int32 MaxPending = 4;

	FMurimMotionPngQueue()
	{
		check(IsInGameThread());
		// FImageUtils cannot load ImageWrapper from a worker. Resolve it before submitting any task.
		if (!FModuleManager::Get().LoadModule(TEXT("ImageWrapper")))
		{
			Fail(TEXT("ImageWrapper unavailable"));
		}
	}

	~FMurimMotionPngQueue()
	{
		// Finish() normally leaves nothing here. Join any abandoned encode before its owner disappears.
		for (const FQueuedMotionPng& Frame : Pending)
		{
			Frame.Encoded.Wait();
		}
	}

	FMurimMotionPngQueue(const FMurimMotionPngQueue&) = delete;
	FMurimMotionPngQueue& operator=(const FMurimMotionPngQueue&) = delete;

	bool HasRequest() const
	{
		return RequestedIndex != INDEX_NONE;
	}

	bool BeginRequest(int32 Index, int32 Limit, uint64 Frame, const FString& Path)
	{
		check(IsInGameThread());
		if (!Failure.IsEmpty())
		{
			return false;
		}
		if (Index >= Limit || Index != Submitted || HasRequest())
		{
			Fail(FString::Printf(TEXT("unexpected motion request %d (limit %d)"), Index, Limit));
			return false;
		}
		RequestedIndex = Index;
		RequestedFrame = Frame;
		RequestedPath = Path;
		return true;
	}

	void RejectViewport()
	{
		Fail(FString::Printf(TEXT("missing, replaced or non-native viewport at motion frame %d"), Submitted));
	}

	bool MatchesRequest(int32 Index, uint64 Frame, const FString& PendingPath, const FString& EnginePath) const
	{
		return HasRequest() && RequestedIndex == Index && RequestedFrame == Frame &&
		       RequestedPath.Equals(PendingPath, ESearchCase::CaseSensitive) &&
		       RequestedPath.Equals(EnginePath, ESearchCase::CaseSensitive);
	}

	void Submit(FString&& Json, FIntPoint Size, const TArray<FColor>& Pixels)
	{
		check(IsInGameThread());
		// No dropped frames and no dependency on game-thread callbacks to free a slot.
		while (!Pending.IsEmpty() && (Pending.Num() >= MaxPending || Pending[0].Encoded.IsReady()))
		{
			FinishOldest();
		}
		if (!Failure.IsEmpty())
		{
			return;
		}
		if (RequestedIndex != Submitted || Json.IsEmpty() || Pixels.IsEmpty() || Pixels.Num() != int64(Size.X) * Size.Y)
		{
			Fail(FString::Printf(TEXT("invalid or missing motion frame %d"), Submitted));
			return;
		}
		TFuture<TArray64<uint8>> Encoded = Async(EAsyncExecution::ThreadPool,
		                                         [Size, Bitmap = Pixels]() mutable
		                                         {
			                                         for (FColor& Pixel : Bitmap)
			                                         {
				                                         Pixel.A = 255;
			                                         }
			                                         TArray64<uint8> Png;
			                                         FImageUtils::PNGCompressImageArray(Size.X, Size.Y, Bitmap, Png);
			                                         return Png;
		                                         });
		Pending.Add(FQueuedMotionPng{MoveTemp(RequestedPath), MoveTemp(Json), MoveTemp(Encoded)});
		RequestedIndex = INDEX_NONE;
		++Submitted;
	}

	/** Joins every encode, publishes what is still valid and returns the first failure, or an empty string. */
	FString Finish(int32 Requested, bool bRecordEnd)
	{
		check(IsInGameThread());
		while (!Pending.IsEmpty())
		{
			FinishOldest();
		}
		if (!bRecordEnd || HasRequest() || Submitted != Requested || Submitted == 0)
		{
			Fail(FString::Printf(TEXT("incomplete motion take (%d of %d frames, record_end %d)"), Submitted, Requested,
			                     bRecordEnd ? 1 : 0));
		}
		return Failure;
	}

private:
	struct FQueuedMotionPng
	{
		FString Path;
		FString Json;
		TFuture<TArray64<uint8>> Encoded;
	};
	TArray<FQueuedMotionPng> Pending;
	int32 RequestedIndex = INDEX_NONE;
	uint64 RequestedFrame = 0;
	FString RequestedPath;
	int32 Submitted = 0;
	FString Failure;

	/** Keeps the first cause and drops any open request, so a later ordinary still is not mistaken for this take. */
	void Fail(const FString& Reason)
	{
		RequestedIndex = INDEX_NONE;
		if (Failure.IsEmpty())
		{
			Failure = Reason;
			// Display, because the owner reports the error once and the automation tests provoke this on purpose.
			UE_LOG(LogMurimGame, Display, TEXT("Motion recording stopped: %s"), *Reason);
		}
	}

	// Write a sibling temp file and close it before exposing its final name. Readers never see a partial file.
	// Never replace a previous take or allow a stale sidecar to certify a new image.
	static bool Publish(IPlatformFile& Files, const FString& Path, const uint8* Bytes, int64 Count)
	{
		const FString Temp = Path + TEXT(".part");
		if (Count <= 0 || Files.FileExists(*Path) || Files.FileExists(*Temp))
		{
			return false;
		}
		TUniquePtr<IFileHandle> Handle(Files.OpenWrite(*Temp));
		if (!Handle)
		{
			return false;
		}
		// No forced device flush. That stalls the game thread twice a frame and guards only against power loss.
		const bool bWritten = Handle->Write(Bytes, Count);
		Handle.Reset();
		if (bWritten && Files.FileSize(*Temp) == Count && Files.MoveFile(*Path, *Temp))
		{
			return true;
		}
		Files.DeleteFile(*Temp);
		return false;
	}

	void FinishOldest()
	{
		FQueuedMotionPng Frame = MoveTemp(Pending[0]);
		Pending.RemoveAt(0, 1, EAllowShrinking::No);
		const TArray64<uint8> Png = Frame.Encoded.Consume();
		if (!Failure.IsEmpty())
		{
			return; // Still join every outstanding task on the failure path.
		}
		IPlatformFile& Files = FPlatformFileManager::Get().GetPlatformFile();
		const FString Sidecar = FPaths::ChangeExtension(Frame.Path, TEXT("meta.json"));
		if (Files.FileExists(*Sidecar) || !Publish(Files, Frame.Path, Png.GetData(), Png.Num()))
		{
			Fail(TEXT("PNG encode or write failed for ") + Frame.Path);
			return;
		}
		const FTCHARToUTF8 Utf8(*Frame.Json);
		if (!Publish(Files, Sidecar, reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length()))
		{
			const bool bRemoved = Files.DeleteFile(*Frame.Path);
			Fail(TEXT("motion sidecar write failed for ") + Frame.Path +
			     (bRemoved ? TEXT("") : TEXT(" (could not remove unpaired PNG)")));
		}
	}
};
#endif
