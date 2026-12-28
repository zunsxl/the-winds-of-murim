#include "Automation/MurimPlaytestTelemetry.h"

#if !UE_BUILD_SHIPPING
#include "Algo/Sort.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/MeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "HAL/PlatformMemory.h"
#include "MaterialDomain.h"
#include "Materials/Material.h"
#include "Materials/MaterialInterface.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
double ComputePercentileSorted(const TArray<double>& Sorted, double Percentile01)
{
	const int32 Count = Sorted.Num();
	if (Count <= 0)
	{
		return 0.0;
	}
	const int32 Index = FMath::Clamp(FMath::CeilToInt(Percentile01 * static_cast<double>(Count)) - 1, 0, Count - 1);
	return Sorted[Index];
}

double ComputeGrowthPct(double Baseline, double EndValue)
{
	if (!FMath::IsFinite(Baseline) || !FMath::IsFinite(EndValue) || Baseline <= 0.0)
	{
		return 0.0;
	}
	return ((EndValue - Baseline) / Baseline) * 100.0;
}

FString SanitizeObjectToken(const FString& RawToken)
{
	FString Out;
	Out.Reserve(RawToken.Len());
	for (const TCHAR Ch : RawToken)
	{
		if (Ch == TEXT('\\') || Ch == TEXT('/') || Ch == TEXT(':'))
		{
			Out.AppendChar(TEXT('_'));
		}
		else if (Ch >= 32 && Ch < 127)
		{
			Out.AppendChar(Ch);
		}
	}
	return Out.IsEmpty() ? TEXT("Unknown") : Out;
}

bool HasValidRenderableMesh(const UMeshComponent* Comp)
{
	if (!IsValid(Comp) || !Comp->IsRegistered() || !Comp->IsVisible() || Comp->bHiddenInGame || Comp->IsEditorOnly())
	{
		return false;
	}
	if (const UStaticMeshComponent* StaticComp = Cast<UStaticMeshComponent>(Comp))
	{
		if (!StaticComp->GetStaticMesh())
		{
			return false;
		}
		if (const UInstancedStaticMeshComponent* IsmComp = Cast<UInstancedStaticMeshComponent>(StaticComp))
		{
			return IsmComp->GetInstanceCount() > 0;
		}
		return true;
	}
	if (const USkeletalMeshComponent* SkelComp = Cast<USkeletalMeshComponent>(Comp))
	{
		return SkelComp->GetSkeletalMeshAsset() != nullptr;
	}
	return false;
}

void AuditSingleMeshComponent(const AActor& Actor, const UMeshComponent& Comp,
                              const UMaterialInterface* DefaultSurfaceMaterial, FMurimMaterialAuditResult& OutResult)
{
	++OutResult.AuditedComponentCount;
	const int32 NumMaterials = Comp.GetNumMaterials();
	for (int32 SlotIdx = 0; SlotIdx < NumMaterials; ++SlotIdx)
	{
		++OutResult.AuditedSlotCount;
		FString MaterialName;
		if (!MurimPlaytestTelemetry::IsMissingOrDefaultMaterial(Comp.GetMaterial(SlotIdx), DefaultSurfaceMaterial,
		                                                        MaterialName))
		{
			continue;
		}
		++OutResult.MissingCount;
		if (OutResult.MissingEntries.Num() < FMurimMaterialAuditResult::MaxStoredEntries)
		{
			OutResult.MissingEntries.Add(MurimPlaytestTelemetry::FormatSanitizedMaterialFinding(
			    Actor.GetName(), Comp.GetName(), SlotIdx, MaterialName));
		}
	}
}
} // namespace

void FMurimWallPerfAccum::Reset()
{
	WallFrameCount = 0;
	TotalWallFrameMs = 0.0;
	HitchCount33ms = 0;
	PeakWallFrameMs = 0.0;
	LastWallTickSec = -1.0;
	StartWallSec = -1.0;
	LastMemorySampleWallSec = -1.0;
	StoredWallSampleCount = 0;
	ReservoirRngState = InitialReservoirSeed;
	MemorySampleCount = 0;
	bHasMemoryBaseline = false;
	MemoryBaselineMiB = 0.0;
	MemoryEndMiB = 0.0;
	MemoryPeakMiB = 0.0;
	VramBaselineMiB = 0.0;
	VramEndMiB = 0.0;
}

void FMurimWallPerfAccum::ResetWallAnchor()
{
	LastWallTickSec = -1.0;
}

void FMurimWallPerfAccum::RecordWallTick(double NowWallSec)
{
	if (!FMath::IsFinite(NowWallSec) || NowWallSec < 0.0)
	{
		return;
	}
	if (StartWallSec < 0.0)
	{
		StartWallSec = NowWallSec;
	}
	if (LastWallTickSec < 0.0)
	{
		LastWallTickSec = NowWallSec;
		return;
	}
	const double DeltaSec = NowWallSec - LastWallTickSec;
	LastWallTickSec = NowWallSec;
	if (!FMath::IsFinite(DeltaSec) || DeltaSec < 0.0)
	{
		return;
	}

	const double DeltaMs = DeltaSec * 1000.0;
	TotalWallFrameMs += DeltaMs;
	PeakWallFrameMs = FMath::Max(PeakWallFrameMs, DeltaMs);
	if (DeltaMs > HitchThresholdMs)
	{
		++HitchCount33ms;
	}
	if (StoredWallSampleCount < MaxWallSamples)
	{
		WallFrameMsSamples[StoredWallSampleCount++] = DeltaMs;
	}
	else
	{
		ReservoirRngState ^= ReservoirRngState >> 12;
		ReservoirRngState ^= ReservoirRngState << 25;
		ReservoirRngState ^= ReservoirRngState >> 27;
		const uint64 RandVal = ReservoirRngState * 2685821657736338717ULL;
		const uint64 Slot = RandVal % static_cast<uint64>(WallFrameCount + 1);
		if (Slot < static_cast<uint64>(MaxWallSamples))
		{
			WallFrameMsSamples[static_cast<int32>(Slot)] = DeltaMs;
		}
	}
	++WallFrameCount;
}

bool FMurimWallPerfAccum::ShouldSampleMemory(double NowWallSec) const
{
	if (!FMath::IsFinite(NowWallSec) || NowWallSec < 0.0)
	{
		return false;
	}
	return !bHasMemoryBaseline || LastMemorySampleWallSec < 0.0 ||
	       (NowWallSec - LastMemorySampleWallSec) >= MemorySampleIntervalSec;
}

void FMurimWallPerfAccum::RecordMemorySample(double NowWallSec,
                                             const UMurimPlaytestHookSubsystem::FMurimMemorySample& Sample)
{
	if (!FMath::IsFinite(NowWallSec) || NowWallSec < 0.0)
	{
		return;
	}
	if (StartWallSec < 0.0)
	{
		StartWallSec = NowWallSec;
	}
	UMurimPlaytestHookSubsystem::FMurimMemorySample Stamped = Sample;
	Stamped.ElapsedWallSec = FMath::Max(0.0, NowWallSec - StartWallSec);
	LastMemorySampleWallSec = NowWallSec;

	if (!bHasMemoryBaseline)
	{
		bHasMemoryBaseline = true;
		MemoryBaselineMiB = Stamped.UsedPhysicalMiB;
		MemoryPeakMiB = Stamped.UsedPhysicalMiB;
		VramBaselineMiB = Stamped.AssetVramMiB;
	}
	MemoryEndMiB = Stamped.UsedPhysicalMiB;
	MemoryPeakMiB = FMath::Max(MemoryPeakMiB, Stamped.UsedPhysicalMiB);
	VramEndMiB = Stamped.AssetVramMiB;

	if (MemorySampleCount < MaxMemorySamples)
	{
		MemorySamples[MemorySampleCount++] = Stamped;
	}
	else
	{
		MemorySamples[MaxMemorySamples - 1] = Stamped;
	}
}

FMurimWallPerfSummary FMurimWallPerfAccum::BuildSummary() const
{
	FMurimWallPerfSummary Summary;
	Summary.WallFrameCount = WallFrameCount;
	Summary.WallDurationSec = TotalWallFrameMs / 1000.0;
	Summary.PeakWallFrameMs = PeakWallFrameMs;
	Summary.HitchCount33ms = HitchCount33ms;
	if (WallFrameCount > 0)
	{
		Summary.MeanWallFrameMs = TotalWallFrameMs / static_cast<double>(WallFrameCount);
	}
	if (Summary.WallDurationSec > 1e-6)
	{
		Summary.HitchesPerMinute = (static_cast<double>(HitchCount33ms) / Summary.WallDurationSec) * 60.0;
	}

	if (StoredWallSampleCount > 0)
	{
		TArray<double> Sorted;
		Sorted.SetNumUninitialized(StoredWallSampleCount);
		for (int32 Idx = 0; Idx < StoredWallSampleCount; ++Idx)
		{
			Sorted[Idx] = WallFrameMsSamples[Idx];
		}
		Algo::Sort(Sorted);
		Summary.P50WallFrameMs = ComputePercentileSorted(Sorted, 0.50);
		Summary.P95WallFrameMs = ComputePercentileSorted(Sorted, 0.95);
		Summary.P99WallFrameMs = ComputePercentileSorted(Sorted, 0.99);
	}

	Summary.MemoryBaselineMiB = MemoryBaselineMiB;
	Summary.MemoryEndMiB = MemoryEndMiB;
	Summary.MemoryPeakMiB = MemoryPeakMiB;
	Summary.MemoryNetGrowthPct = ComputeGrowthPct(MemoryBaselineMiB, MemoryEndMiB);
	Summary.VramBaselineMiB = VramBaselineMiB;
	Summary.VramEndMiB = VramEndMiB;
	Summary.VramNetGrowthPct = ComputeGrowthPct(VramBaselineMiB, VramEndMiB);

	Summary.MemorySamples.Reserve(MemorySampleCount);
	for (int32 Idx = 0; Idx < MemorySampleCount; ++Idx)
	{
		Summary.MemorySamples.Add(MemorySamples[Idx]);
	}
	return Summary;
}

void FMurimHeroWatchdog::Reset()
{
	bMoveInputHeld = false;
	bHasLastFeet = false;
	bHasAnchor = false;
	LastFeetCm = FVector::ZeroVector;
	AnchorFeetCm = FVector::ZeroVector;
	AnchorWallSec = 0.0;
	TotalTravelCm = 0.0;
	StuckEventCount = 0;
}

void FMurimHeroWatchdog::ResetAnchor()
{
	bHasAnchor = false;
}

void FMurimHeroWatchdog::NotifyTeleport()
{
	bHasLastFeet = false;
	bHasAnchor = false;
}

void FMurimHeroWatchdog::SetMoveInputHeld(bool bHeld)
{
	bMoveInputHeld = bHeld;
	if (!bHeld)
	{
		bHasAnchor = false;
	}
}

bool FMurimHeroWatchdog::Update(double NowWallSec, bool bHeroLiveInCity, const FVector& HeroFeetCm)
{
	if (!bHeroLiveInCity)
	{
		bMoveInputHeld = false;
		bHasLastFeet = false;
		bHasAnchor = false;
		return false;
	}

	if (bHasLastFeet)
	{
		const double StepCm = FVector::Dist2D(LastFeetCm, HeroFeetCm);
		if (FMath::IsFinite(StepCm) && StepCm > 0.0)
		{
			TotalTravelCm += StepCm;
		}
	}
	LastFeetCm = HeroFeetCm;
	bHasLastFeet = true;

	if (!bMoveInputHeld || !FMath::IsFinite(NowWallSec))
	{
		bHasAnchor = false;
		return false;
	}
	if (!bHasAnchor)
	{
		AnchorFeetCm = HeroFeetCm;
		AnchorWallSec = NowWallSec;
		bHasAnchor = true;
		return false;
	}

	if (FVector::Dist2D(AnchorFeetCm, HeroFeetCm) >= MinProgressCm)
	{
		AnchorFeetCm = HeroFeetCm;
		AnchorWallSec = NowWallSec;
		return false;
	}
	if ((NowWallSec - AnchorWallSec) >= StuckWindowSec)
	{
		++StuckEventCount;
		AnchorFeetCm = HeroFeetCm;
		AnchorWallSec = NowWallSec;
		return true;
	}
	return false;
}

namespace MurimPlaytestTelemetry
{
bool ShouldSuppressCursorWarp(bool bScriptRunning, bool bRenderingOffScreen, bool bNoCursorWarpFlag)
{
	return bScriptRunning || bRenderingOffScreen || bNoCursorWarpFlag;
}

UMurimPlaytestHookSubsystem::FMurimMemorySample SampleCurrentProcessMemory(double AssetVramMiB, double RenderTargetMiB)
{
	const FPlatformMemoryStats MemStats = FPlatformMemory::GetStats();
	constexpr double BytesToMiB = 1.0 / (1024.0 * 1024.0);
	UMurimPlaytestHookSubsystem::FMurimMemorySample Out;
	Out.UsedPhysicalMiB = static_cast<double>(MemStats.UsedPhysical) * BytesToMiB;
	Out.PeakUsedPhysicalMiB = static_cast<double>(MemStats.PeakUsedPhysical) * BytesToMiB;
	Out.UsedVirtualMiB = static_cast<double>(MemStats.UsedVirtual) * BytesToMiB;
	Out.AssetVramMiB = FMath::Max(0.0, AssetVramMiB);
	Out.RenderTargetMiB = FMath::Max(0.0, RenderTargetMiB);
	return Out;
}

void AppendWallPerfSummaryToJson(FJsonObject& Target, const FMurimWallPerfSummary& Wall)
{
	Target.SetNumberField(TEXT("wallFrameCount"), Wall.WallFrameCount);
	Target.SetNumberField(TEXT("wallDurationSec"), Wall.WallDurationSec);
	Target.SetNumberField(TEXT("meanWallFrameMs"), Wall.MeanWallFrameMs);
	Target.SetNumberField(TEXT("p50WallFrameMs"), Wall.P50WallFrameMs);
	Target.SetNumberField(TEXT("p95WallFrameMs"), Wall.P95WallFrameMs);
	Target.SetNumberField(TEXT("p99WallFrameMs"), Wall.P99WallFrameMs);
	Target.SetNumberField(TEXT("peakWallFrameMs"), Wall.PeakWallFrameMs);
	Target.SetNumberField(TEXT("hitchCount33ms"), Wall.HitchCount33ms);
	Target.SetNumberField(TEXT("hitchesPerMinute"), Wall.HitchesPerMinute);
	Target.SetNumberField(TEXT("memoryBaselineMiB"), Wall.MemoryBaselineMiB);
	Target.SetNumberField(TEXT("memoryEndMiB"), Wall.MemoryEndMiB);
	Target.SetNumberField(TEXT("memoryPeakMiB"), Wall.MemoryPeakMiB);
	Target.SetNumberField(TEXT("memoryNetGrowthPct"), Wall.MemoryNetGrowthPct);
	Target.SetNumberField(TEXT("vramBaselineMiB"), Wall.VramBaselineMiB);
	Target.SetNumberField(TEXT("vramEndMiB"), Wall.VramEndMiB);
	Target.SetNumberField(TEXT("vramNetGrowthPct"), Wall.VramNetGrowthPct);

	TArray<TSharedPtr<FJsonValue>> SamplesJson;
	SamplesJson.Reserve(Wall.MemorySamples.Num());
	for (const UMurimPlaytestHookSubsystem::FMurimMemorySample& Sample : Wall.MemorySamples)
	{
		TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
		Obj->SetNumberField(TEXT("elapsedWallSec"), Sample.ElapsedWallSec);
		Obj->SetNumberField(TEXT("usedPhysicalMiB"), Sample.UsedPhysicalMiB);
		Obj->SetNumberField(TEXT("peakUsedPhysicalMiB"), Sample.PeakUsedPhysicalMiB);
		Obj->SetNumberField(TEXT("usedVirtualMiB"), Sample.UsedVirtualMiB);
		Obj->SetNumberField(TEXT("assetVramMiB"), Sample.AssetVramMiB);
		Obj->SetNumberField(TEXT("renderTargetMiB"), Sample.RenderTargetMiB);
		SamplesJson.Add(MakeShared<FJsonValueObject>(Obj));
	}
	Target.SetArrayField(TEXT("memorySamples"), SamplesJson);
}

const TCHAR* SessionStateToString(EMurimGameSessionState State)
{
	switch (State)
	{
	case EMurimGameSessionState::TitleScreen:
		return TEXT("TitleScreen");
	case EMurimGameSessionState::LiveCity:
		return TEXT("LiveCity");
	case EMurimGameSessionState::PauseMenu:
		return TEXT("PauseMenu");
	case EMurimGameSessionState::SettingsModal:
		return TEXT("SettingsModal");
	case EMurimGameSessionState::PassTimeModal:
		return TEXT("PassTimeModal");
	default:
		return TEXT("Unknown");
	}
}

bool TryParseSessionStateName(const FString& RawName, EMurimGameSessionState& OutState)
{
	struct FStateEntry
	{
		const TCHAR* Name;
		EMurimGameSessionState State;
	};
	static constexpr FStateEntry Entries[] = {
	    {TEXT("TitleScreen"), EMurimGameSessionState::TitleScreen},
	    {TEXT("LiveCity"), EMurimGameSessionState::LiveCity},
	    {TEXT("PauseMenu"), EMurimGameSessionState::PauseMenu},
	    {TEXT("SettingsModal"), EMurimGameSessionState::SettingsModal},
	    {TEXT("PassTimeModal"), EMurimGameSessionState::PassTimeModal},
	};
	for (const FStateEntry& Entry : Entries)
	{
		if (RawName.Equals(Entry.Name, ESearchCase::IgnoreCase))
		{
			OutState = Entry.State;
			return true;
		}
	}
	return false;
}

const TCHAR* PlayModeToString(EMurimPlayMode Mode)
{
	return Mode == EMurimPlayMode::Hero ? TEXT("Hero") : TEXT("Inspection");
}

bool IsMissingOrDefaultMaterial(const UMaterialInterface* Material, const UMaterialInterface* DefaultSurfaceMaterial,
                                FString& OutMaterialName)
{
	if (!Material)
	{
		OutMaterialName = TEXT("nullptr");
		return true;
	}
	OutMaterialName = Material->GetName();
	if (DefaultSurfaceMaterial && Material == DefaultSurfaceMaterial)
	{
		return true;
	}
	if (OutMaterialName.Contains(TEXT("WorldGridMaterial"), ESearchCase::IgnoreCase) ||
	    OutMaterialName.Contains(TEXT("DefaultMaterial"), ESearchCase::IgnoreCase))
	{
		return true;
	}
	if (const UMaterial* BaseMat = Material->GetMaterial())
	{
		const FString BaseName = BaseMat->GetName();
		const bool bIsDefaultBase =
		    (DefaultSurfaceMaterial && BaseMat == DefaultSurfaceMaterial) ||
		    BaseName.Contains(TEXT("WorldGridMaterial"), ESearchCase::IgnoreCase) ||
		    BaseName.Contains(TEXT("DefaultMaterial"), ESearchCase::IgnoreCase);
		if (bIsDefaultBase)
		{
			return true;
		}
	}
	return false;
}

FString FormatSanitizedMaterialFinding(const FString& ActorName, const FString& ComponentName, int32 SlotIndex,
                                       const FString& MaterialName)
{
	return FString::Printf(TEXT("%s.%s[%d]=%s"), *SanitizeObjectToken(ActorName), *SanitizeObjectToken(ComponentName),
	                       SlotIndex, *SanitizeObjectToken(MaterialName));
}

FMurimMaterialAuditResult AuditWorldMaterials(UWorld& World)
{
	FMurimMaterialAuditResult Result;
	const UMaterialInterface* DefaultSurfaceMat = GEngine ? UMaterial::GetDefaultMaterial(MD_Surface) : nullptr;
	TInlineComponentArray<UMeshComponent*> MeshComps;

	for (TActorIterator<AActor> It(&World); It; ++It)
	{
		const AActor* Actor = *It;
		if (!IsValid(Actor) || Actor->IsHidden())
		{
			continue;
		}
		MeshComps.Reset();
		Actor->GetComponents(MeshComps);
		for (const UMeshComponent* Comp : MeshComps)
		{
			if (HasValidRenderableMesh(Comp))
			{
				AuditSingleMeshComponent(*Actor, *Comp, DefaultSurfaceMat, Result);
			}
		}
	}
	return Result;
}

FString BuildMaterialAuditJson(const FString& RunId, const FString& CheckId, const FMurimMaterialAuditResult& Result)
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("schemaVersion"), 1);
	Root->SetStringField(TEXT("runId"), RunId);
	Root->SetStringField(TEXT("checkId"), CheckId);
	Root->SetNumberField(TEXT("auditedComponentCount"), Result.AuditedComponentCount);
	Root->SetNumberField(TEXT("auditedSlotCount"), Result.AuditedSlotCount);
	Root->SetNumberField(TEXT("missingMaterialCount"), Result.MissingCount);

	TArray<TSharedPtr<FJsonValue>> EntriesJson;
	EntriesJson.Reserve(Result.MissingEntries.Num());
	for (const FString& Entry : Result.MissingEntries)
	{
		EntriesJson.Add(MakeShared<FJsonValueString>(Entry));
	}
	Root->SetArrayField(TEXT("missingMaterials"), EntriesJson);

	FString OutJson;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	FJsonSerializer::Serialize(Root, Writer);
	return OutJson;
}
} // namespace MurimPlaytestTelemetry
#endif
