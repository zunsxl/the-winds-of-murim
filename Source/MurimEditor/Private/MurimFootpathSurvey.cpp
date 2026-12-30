#include "MurimCityAssemblyLibrary.h"
#include "Engine/World.h"
#include "Residents/MurimFooting.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/MemoryWriter.h"
#include "StaticMeshCompiler.h"

namespace MurimFootpathSurvey
{
// A column may contain a room below another room, a landing or the ramp under some treads.
// Only advance from an actual floor. A trace from the sky would find the roof instead.
struct FSample
{
	int32 Column;
	int32 Below;
	float Height;
};

struct FGround
{
	FMurimFooting Footing;
	const int32 Pitch;
	const int32 Size;
	const TArray<uint8>& Mask;
	TArray<int32> Heads;
	TArray<FSample> Samples;

	FGround(const UWorld& World, int32 InPitch, int32 InSize, const TArray<uint8>& InMask)
	    : Footing(World, nullptr, true), Pitch(InPitch), Size(InSize), Mask(InMask)
	{
		Heads.Init(INDEX_NONE, Mask.Num());
	}

	void Visit(int32 Column, double Height)
	{
		if (!Mask.IsValidIndex(Column) || Mask[Column] == 0)
		{
			return;
		}
		for (int32 I = Heads[Column]; I != INDEX_NONE; I = Samples[I].Below)
		{
			if (FMath::Abs(Samples[I].Height - Height) < 75.0)
			{
				return;
			}
		}
		const FVector At((Column % Size - Size / 2) * Pitch, (Column / Size - Size / 2) * Pitch, Height);
		double Floor = 0.0;
		if (Footing.FloorAt(At, Floor) && Footing.CanStand(FVector(At.X, At.Y, Floor), 0.5f))
		{
			Heads[Column] = Samples.Add({Column, Heads[Column], static_cast<float>(Floor)});
		}
	}

	void Flood(const TArray<FVector>& Seeds)
	{
		for (const FVector& Point : Seeds)
		{
			const int32 X = FMath::RoundToInt(Point.X / Pitch) + Size / 2;
			const int32 Y = FMath::RoundToInt(Point.Y / Pitch) + Size / 2;
			Visit(X + Y * Size, Point.Z);
		}
		for (int32 I = 0; I < Samples.Num(); ++I)
		{
			const FSample Current = Samples[I];
			for (int32 Delta : {1, -1, Size, -Size})
			{
				Visit(Current.Column + Delta, Current.Height);
			}
			if (I % 250000 == 0)
			{
				UE_LOG(LogTemp, Display, TEXT("[SJX] Surveyed %d supports, %d pending"), I, Samples.Num() - I);
			}
		}
	}
};
} // namespace MurimFootpathSurvey

bool UMurimCityAssemblyLibrary::SurveyFootpaths(UWorld* World, int32 PitchCm, const TArray<FVector>& Seeds)
{
	using namespace MurimFootpathSurvey;
	if (!World || PitchCm < 10 || PitchCm > 30 || Seeds.IsEmpty())
	{
		return false;
	}
	FStaticMeshCompilingManager::Get().FinishAllCompilation();
	const FString Folder = FPaths::ProjectSavedDir() / TEXT("Crossings/Navigation");
	const int32 Size = 2 * (54000 / PitchCm);
	TArray<uint8> Mask;
	if (!FFileHelper::LoadFileToArray(Mask, *(Folder / TEXT("mask.bin"))) || Mask.Num() != Size * Size)
	{
		return false;
	}
	FGround Ground(*World, PitchCm, Size, Mask);
	Ground.Flood(Seeds);
	// Scratch data for the offline builder only. One grid column and its floor in centimetres per record.
	TArray<uint8> Bytes;
	FMemoryWriter Writer(Bytes);
	for (FSample& Spot : Ground.Samples)
	{
		Writer << Spot.Column << Spot.Height;
	}
	return !Bytes.IsEmpty() && FFileHelper::SaveArrayToFile(Bytes, *(Folder / TEXT("support.bin")));
}

TArray<int32> UMurimCityAssemblyLibrary::CheckFootpathRuns(UWorld* World, const TArray<FVector>& Points,
                                                           const TArray<FIntPoint>& Runs)
{
	if (!World)
	{
		return {INDEX_NONE};
	}
	FStaticMeshCompilingManager::Get().FinishAllCompilation();
	const FMurimFooting Footing(*World, nullptr, true);
	TBitArray<> Standing(false, Points.Num());
	for (int32 I = 0; I < Points.Num(); ++I)
	{
		// Arrival and departure must agree even at the edge of a tread or a wall cap.
		const FVector& At = Points[I];
		double Floor = 0.0;
		Standing[I] = Footing.FloorAt(At, Floor) && FMath::Abs(Floor - At.Z) < 3.0 &&
		              Footing.CanStand(FVector(At.X, At.Y, Floor));
	}
	TArray<int32> Failed;
	for (int32 I = 0; I < Runs.Num(); ++I)
	{
		const FIntPoint Run = Runs[I];
		if (!Points.IsValidIndex(Run.X) || !Points.IsValidIndex(Run.Y) || !Standing[Run.X] || !Standing[Run.Y] ||
		    !Footing.Measure(Points[Run.X], Points[Run.Y]) || !Footing.Measure(Points[Run.Y], Points[Run.X]))
		{
			Failed.Add(I);
		}
	}
	return Failed;
}
