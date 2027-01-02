#include "Core/MurimTimeWeatherSubsystem.h"
#include "Core/MurimTimeWeatherInternal.h"
#include "Async/Async.h"
#include "Camera/MurimGhostCamera.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/LocalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/Level.h"
#include "Engine/Light.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CoreDelegates.h"
#include "Residents/MurimResidentLaneSubsystem.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "NiagaraActor.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceArrayFloat.h"
#include "NiagaraDataInterfaceArrayFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Settings/MurimUserSettings.h"
#include "World/MurimBerthActor.h"
#include "World/MurimCityFallbackDataActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
using MurimTimeWeatherInternal::ComputeCombinedValleyMistRate;
using MurimTimeWeatherInternal::ComputeMistOnlyRate;
using MurimTimeWeatherInternal::ComputeTimePhaseWeights;
using MurimTimeWeatherInternal::FTimePhaseWeights;
using MurimTimeWeatherInternal::GetVfxSpawnRateForSlot;
using MurimTimeWeatherInternal::RestoreBaseLights;

// The map also has a mixed batch with two bank sites and twelve quay drains. Only the complete
// authored set may use the bank trajectory. Never use editor labels, camera distance or a cell ID.
void BindCrossingsBankRunoff(UNiagaraComponent* Comp)
{
	const UWorld* World = Comp->GetWorld();
	if (!World || UWorld::RemovePIEPrefix(World->GetMapName()) != FPaths::GetBaseFilename(MurimAssetPaths::CrossingsMap) ||
	    !Comp->GetAsset() || Comp->GetAsset()->GetPathName() != MurimAssetPaths::SJDrainVfx)
	{
		return;
	}
	const TArray<FVector> Sites = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
	    Comp, MurimNiagaraParams::SourceLocations);
	if (Sites.Num() != 5)
	{
		return;
	}
	UNiagaraSystem* Runoff =
	    TSoftObjectPtr<UNiagaraSystem>(FSoftObjectPath(MurimAssetPaths::CrossingsBankRunoff)).LoadSynchronous();
	if (!Runoff)
	{
		return;
	}
	const FNiagaraVariable Sources(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass()),
	                               MurimNiagaraParams::SourceLocations);
	const auto* Match =
	    Cast<UNiagaraDataInterfaceArrayPosition>(Runoff->GetExposedParameters().GetDataInterface(Sources));
	const TArray<FVector> Bounds = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector(
	    Comp, MurimNiagaraParams::SourceExtents);
	if (!Match || Match->PositionData.Num() != Sites.Num() || Bounds.Num() != Sites.Num())
	{
		return;
	}
	for (int32 I = 0; I < Sites.Num(); ++I)
	{
		if (!Match->PositionData[I].Equals(FVector3f(Sites[I]), 0.01f) || !Bounds[I].Equals(FVector(30.0), 0.01))
		{
			return;
		}
	}
	// Preserve both per-component data interfaces and clock overrides. Rebinding skips this component
	// because it already has the runoff asset. The SJ_Drain tag continues to drive its normal rain gate.
	Comp->SetAsset(Runoff, /*bResetExistingOverrideParameters=*/false);
}

FLinearColor ToLinearColor(const FMurimVec3& V)
{
	return FLinearColor(static_cast<float>(V.X), static_cast<float>(V.Y), static_cast<float>(V.Z), 0.0f);
}

void SetMpcScalarIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName, float NewVal,
                           float& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetScalarParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

void SetMpcVectorIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName,
                           const FLinearColor& NewVal, FLinearColor& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetVectorParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

struct FMpcScalarField
{
	const FName* ParamName;
	float FMurimMpcParameterSnapshot::* Field;
};

struct FMpcVectorField
{
	const FName* ParamName;
	FLinearColor FMurimMpcParameterSnapshot::* Field;
};

// Every scalar pushed as is. UrbanLightWeight is pushed on its own because the lamp test can override it.
const FMpcScalarField MpcScalarFields[] = {
    {&MurimMpcParams::TimeOfDay01, &FMurimMpcParameterSnapshot::TimeOfDay01},
    {&MurimMpcParams::SeasonIndex, &FMurimMpcParameterSnapshot::SeasonIndex},
    {&MurimMpcParams::SeasonProgress, &FMurimMpcParameterSnapshot::SeasonProgress},
    {&MurimMpcParams::Wetness, &FMurimMpcParameterSnapshot::Wetness},
    {&MurimMpcParams::SnowCover, &FMurimMpcParameterSnapshot::SnowCover},
    {&MurimMpcParams::FrostLevel, &FMurimMpcParameterSnapshot::FrostLevel},
    {&MurimMpcParams::MistDensity, &FMurimMpcParameterSnapshot::MistDensity},
    {&MurimMpcParams::CloudCoverage, &FMurimMpcParameterSnapshot::CloudCoverage},
    {&MurimMpcParams::WindStrength, &FMurimMpcParameterSnapshot::WindStrength},
    {&MurimMpcParams::WindTime, &FMurimMpcParameterSnapshot::WindTime},
    {&MurimMpcParams::DeciduousBareness, &FMurimMpcParameterSnapshot::DeciduousBareness},
    {&MurimMpcParams::SpringBlossomWeight, &FMurimMpcParameterSnapshot::SpringBlossomWeight},
    {&MurimMpcParams::RainIntensity, &FMurimMpcParameterSnapshot::RainIntensity},
    {&MurimMpcParams::SnowIntensity, &FMurimMpcParameterSnapshot::SnowIntensity},
    {&MurimMpcParams::AutumnLeafFallActive, &FMurimMpcParameterSnapshot::AutumnLeafFallActive},
    {&MurimMpcParams::SimulationPaused, &FMurimMpcParameterSnapshot::SimulationPaused},
    {&MurimMpcParams::PuddleFill, &FMurimMpcParameterSnapshot::PuddleFill},
    {&MurimMpcParams::MorningMistWeight, &FMurimMpcParameterSnapshot::MorningMistWeight},
    {&MurimMpcParams::SunbeamIntensity, &FMurimMpcParameterSnapshot::SunbeamIntensity},
    {&MurimMpcParams::WarmFloraActivity, &FMurimMpcParameterSnapshot::WarmFloraActivity},
    {&MurimMpcParams::WarmFloraYellowing, &FMurimMpcParameterSnapshot::WarmFloraYellowing},
    {&MurimMpcParams::BlossomPetalWeight, &FMurimMpcParameterSnapshot::BlossomPetalWeight},
    {&MurimMpcParams::SunlitMoteWeight, &FMurimMpcParameterSnapshot::SunlitMoteWeight},
    {&MurimMpcParams::FireflyWeight, &FMurimMpcParameterSnapshot::FireflyWeight},
    {&MurimMpcParams::WindGustStrength, &FMurimMpcParameterSnapshot::WindGustStrength},
};

const FMpcVectorField MpcVectorFields[] = {
    {&MurimMpcParams::WindDirection, &FMurimMpcParameterSnapshot::WindDirection},
    {&MurimMpcParams::SunDirection, &FMurimMpcParameterSnapshot::SunDirection},
    {&MurimMpcParams::MoonDirection, &FMurimMpcParameterSnapshot::MoonDirection},
    {&MurimMpcParams::SeasonalFoliageTint, &FMurimMpcParameterSnapshot::SeasonalFoliageTint},
    {&MurimMpcParams::ShelterBoundsMinMax, &FMurimMpcParameterSnapshot::ShelterBoundsMinMax},
};

FBox ComputeShelterWorldBounds(const AMurimInteriorShelterVolume& Volume)
{
	const UBoxComponent* Box = Volume.GetShelterBoxComponent();
	if (!Box)
	{
		return FBox(ForceInit);
	}
	const FVector Extent = Box->GetUnscaledBoxExtent();
	return FBox(-Extent, Extent).TransformBy(Box->GetComponentTransform()).ExpandBy(1.0);
}

bool ShouldStepBerthThisFrame(const AMurimBerthActor& Berth, const FVector& CamLoc, uint32 Idx, uint32 StepSlice,
                              double& OutDistSqCm)
{
	constexpr double NearDistSqCm = 4000.0 * 4000.0;  // <= 40 m: every 2nd frame (~30 Hz) staggered
	constexpr double MidDistSqCm = 10000.0 * 10000.0; // 40..100 m: every 4th frame (~15 Hz) staggered
	constexpr double FarDistSqCm = 26000.0 * 26000.0; // 100..260 m: every 8th frame staggered; > 260 m: paused
	OutDistSqCm = FVector::DistSquared(CamLoc, Berth.GetActorLocation());
	if (OutDistSqCm > FarDistSqCm)
	{
		return false;
	}
	if (OutDistSqCm > NearDistSqCm && !Berth.WasRecentlyRendered(0.5f))
	{
		return false;
	}
	if (OutDistSqCm > MidDistSqCm)
	{
		return (Idx & 7u) == (StepSlice & 7u);
	}
	if (OutDistSqCm > NearDistSqCm)
	{
		return (Idx & 3u) == (StepSlice & 3u);
	}
	return (Idx & 1u) == (StepSlice & 1u);
}

struct FBerthStepQuery
{
	FVector CamLoc = FVector::ZeroVector;
	uint32 StepSlice = 0;
	bool bHasView = false;
	bool bForceAll = false;
	bool bUseDistanceLod = false;
};

bool ResolveBerthStepDistance(const AMurimBerthActor& Berth, uint32 Idx, const FBerthStepQuery& Query,
                              double& OutDistCm)
{
	constexpr double FarDistSqCm = 26000.0 * 26000.0;
	if (Query.bForceAll || !Query.bHasView)
	{
		OutDistCm = 0.0;
		return true;
	}
	double DistSqCm = 0.0;
	if (Query.bUseDistanceLod)
	{
		if (!ShouldStepBerthThisFrame(Berth, Query.CamLoc, Idx, Query.StepSlice, DistSqCm))
		{
			return false;
		}
	}
	else
	{
		DistSqCm = FVector::DistSquared(Query.CamLoc, Berth.GetActorLocation());
		if (DistSqCm > FarDistSqCm)
		{
			return false;
		}
	}
	OutDistCm = FMath::Sqrt(DistSqCm);
	return true;
}

const FName& GetVfxSceneTag(int32 SlotIdx)
{
	static const FName* const VfxTags[8] = {
	    &MurimSceneTags::ValleyMistVfx,   &MurimSceneTags::RainVfx,          &MurimSceneTags::SnowVfx,
	    &MurimSceneTags::AutumnLeavesVfx, &MurimSceneTags::BlossomPetalsVfx, &MurimSceneTags::SunlitMotesVfx,
	    &MurimSceneTags::FirefliesVfx,    &MurimSceneTags::WindGustVfx,
	};
	return *VfxTags[SlotIdx];
}

UMaterialParameterCollection* LoadParameterCollectionIfPresent(const TCHAR* ObjectPath)
{
	const TSoftObjectPtr<UMaterialParameterCollection> SoftMpc{FSoftObjectPath(ObjectPath)};
	if (UMaterialParameterCollection* Existing = SoftMpc.Get())
	{
		return Existing;
	}
	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(ObjectPath));
	return FPackageName::DoesPackageExist(PackageName) ? SoftMpc.LoadSynchronous() : nullptr;
}

bool IsFoliageCrownMaterialName(FName MatName)
{
	static const FName GrassBladeName(TEXT("MI_Grass_Blade"));
	static const FName ReedName(TEXT("MI_Reed"));
	if (MatName == GrassBladeName || MatName == ReedName)
	{
		return true;
	}
	TCHAR Buf[FName::StringBufferSize];
	const uint32 Len = MatName.ToString(Buf);
	return Len >= 8 && FCString::Strncmp(Buf, TEXT("MI_Leaf_"), 8) == 0;
}

UNiagaraComponent* GetNiagaraComponentFast(AActor* Actor)
{
	if (ANiagaraActor* NiagaraActor = Cast<ANiagaraActor>(Actor))
	{
		return NiagaraActor->GetNiagaraComponent();
	}
	return Actor ? Actor->FindComponentByClass<UNiagaraComponent>() : nullptr;
}

void BuildShelterGridAndBoxes(const TArray<FMurimBuildingShelterSpec>& InShelters, FMurimShelterGrid& OutGrid,
                              TArray<FVector4f>& OutRoofBoxes)
{
	OutRoofBoxes.Reset();
	OutGrid.Reset();
	if (InShelters.IsEmpty())
	{
		return;
	}

	TArray<FMurimBuildingShelterSpec> SortedShelters = InShelters;
	SortedShelters.Sort([](const FMurimBuildingShelterSpec& A, const FMurimBuildingShelterSpec& B)
	                    { return A.Id < B.Id; });

	TArray<FMurimCoverBox> CoverBoxes;
	CoverBoxes.Reserve(FMath::Min(SortedShelters.Num(), MurimConfigLimits::MaxCoverBoxes));
	for (const FMurimBuildingShelterSpec& B : SortedShelters)
	{
		if (CoverBoxes.Num() >= MurimConfigLimits::MaxCoverBoxes)
		{
			break;
		}
		CoverBoxes.Add(FMurimCoverBox{static_cast<double>(B.MinXCm), static_cast<double>(B.MinYCm),
		                              static_cast<double>(B.FloorZCm), static_cast<double>(B.MaxXCm),
		                              static_cast<double>(B.MaxYCm), static_cast<double>(B.RoofZCm)});
	}

	FString GridError;
	if (!OutGrid.Build(CoverBoxes, GridError))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("ShelterGrid build rejected: %s"), *GridError);
		return;
	}

	OutRoofBoxes.SetNumZeroed(CoverBoxes.Num() * 2);
	for (int32 Idx = 0; Idx < CoverBoxes.Num(); ++Idx)
	{
		const FMurimCoverBox& B = CoverBoxes[Idx];
		OutRoofBoxes[Idx * 2] = FVector4f(static_cast<float>(B.MinXCm), static_cast<float>(B.MinYCm),
		                                  static_cast<float>(B.MaxXCm), static_cast<float>(B.MaxYCm));
		OutRoofBoxes[Idx * 2 + 1] =
		    FVector4f(static_cast<float>(B.FloorZCm), static_cast<float>(B.RoofZCm), 0.0f, 0.0f);
	}
}

void LoadCrossingsAtmosphereProfile(FMurimAtmosphereProfile& OutProfile)
{
	FString ProfileError;
	if (!FMurimAtmosphereProfile::LoadFromFile(UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::Atmosphere),
	                                           OutProfile, ProfileError))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("City atmosphere rejected (%s). Using the shared lighting drivers."),
		       *ProfileError);
	}
}

void LoadOpenAirBuildingIds(TSet<FString>& OutBuildingIds, const FString& OverrideFullPath = FString())
{
	OutBuildingIds.Reset();
	TArray<FMurimCrossingsLot> Lots;
	UMurimConfigFileLoader::LoadCrossingsLots(Lots, OverrideFullPath);
	for (const FMurimCrossingsLot& Lot : Lots)
	{
		if (Lot.bOpenAir)
		{
			OutBuildingIds.Add(Lot.Id);
		}
	}
}

bool IsLocalLight(const AActor& Actor)
{
	return Actor.ActorHasTag(MurimSceneTags::UrbanLight) || Actor.ActorHasTag(MurimSceneTags::WindowLight) ||
	       Actor.ActorHasTag(MurimSceneTags::LowTierInteriorFill);
}
} // namespace

bool UMurimTimeWeatherSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimTimeWeatherSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	UMurimConfigFileLoader::SelectCityDataForWorld(GetWorld());
	RefreshShuangjinCityWorldFlag();

	UMurimConfigFileLoader::LoadClockConfig(ClockConfig);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherConfig);
	UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(DistrictsConfig);
	UMurimConfigFileLoader::LoadShuangjinBoundsConfig(BoundsConfig);
	UMurimConfigFileLoader::LoadShuangjinMotionConfig(MotionConfig);
	ShelterBoundsMinMaxCm = FVector4f(
	    static_cast<float>(BoundsConfig.ShelterBoundsMinXCm), static_cast<float>(BoundsConfig.ShelterBoundsMinYCm),
	    static_cast<float>(BoundsConfig.ShelterBoundsMaxXCm), static_cast<float>(BoundsConfig.ShelterBoundsMaxYCm));
	if (GIsAutomationTesting)
	{
		LoadAndBuildShelterDataSync();
	}
	else
	{
		OpenAirBuildingIds.Reset();
		bShelterDataReady = false;
	}
	AtmosphereProfile = FMurimAtmosphereProfile{};
	if (ShouldLoadCrossingsOpenAirIds())
	{
		LoadCrossingsAtmosphereProfile(AtmosphereProfile);
	}

	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
	ClockModel.Configure(ClockConfig);
	WeatherModel.Configure(WeatherConfig, ActiveWorldSeed);
	DistrictModel.Configure(DistrictsConfig);
	MotionModel.Configure(MotionConfig);

	CachedMpcAsset = LoadParameterCollectionIfPresent(MurimAssetPaths::MpcWorldState);
	CachedSJMotionMpcAsset = LoadParameterCollectionIfPresent(MurimAssetPaths::MpcSJMotion);

	FocusDeactivatedHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
	    this, &UMurimTimeWeatherSubsystem::HandleApplicationDeactivated);

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		SettingsChangedHandle = Settings->OnGraphicsSettingsChanged().AddUObject(
		    this, &UMurimTimeWeatherSubsystem::HandleUserSettingsChanged);
	}
	LevelAddedHandle =
	    FWorldDelegates::LevelAddedToWorld.AddUObject(this, &UMurimTimeWeatherSubsystem::HandleLevelAddedToWorld);

	ConfigureTitleScreenModels();
	BuildMpcSnapshot();
}

void UMurimTimeWeatherSubsystem::HandleUserSettingsChanged()
{
	if (!bWorldBindingsResolved || bDeferInitialOutputPush)
	{
		return;
	}
	bHasCheckedCameraShelter = false;
	bHasVfxCullCamPos = false;
	bHasLightCullCamPos = false;
	UpdateCameraShelterAndDistrict();
	UpdateLightingAndVfx(true);
}

bool UMurimTimeWeatherSubsystem::ShouldLoadCrossingsOpenAirIds() const
{
	return UMurimConfigFileLoader::GetActiveCityData() == EMurimCityData::Crossings && bCachedIsShuangjinCityWorld;
}

void UMurimTimeWeatherSubsystem::LoadAndBuildShelterDataSync()
{
	bLoadedBuildingsFromDisk =
	    UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BuildingShelters, ShelterBoundsMinMaxCm);
	BuildShelterRoofBoxesArray();
	if (ShouldLoadCrossingsOpenAirIds())
	{
		LoadOpenAirBuildingIds(OpenAirBuildingIds);
	}
	else
	{
		OpenAirBuildingIds.Reset();
	}
	bShelterDataReady = true;
}

void UMurimTimeWeatherSubsystem::BeginAsyncShelterGridPreload()
{
	if (GIsAutomationTesting)
	{
		return;
	}
	DispatchAsyncShelterGridPreload();
}

void UMurimTimeWeatherSubsystem::DispatchAsyncShelterGridPreload()
{
	if (bShelterDataReady || PendingShelterBuild.IsValid())
	{
		return;
	}
	const FString BuildingsPath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::ShuangjinBuildings);
	const bool bLoadOpenAir = ShouldLoadCrossingsOpenAirIds();
	PendingShelterBuild = Async(
	    EAsyncExecution::ThreadPool,
	    [BuildingsPath, bLoadOpenAir]() -> FAsyncShelterBuildResult
	    {
		    FAsyncShelterBuildResult Out;
		    Out.bLoadedFromDisk = UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(
		        Out.BuildingShelters, Out.ShelterBoundsMinMaxCm, BuildingsPath);
		    BuildShelterGridAndBoxes(Out.BuildingShelters, Out.ShelterGrid, Out.ShelterRoofBoxArray);
		    if (bLoadOpenAir)
		    {
			    LoadOpenAirBuildingIds(Out.OpenAirBuildingIds, BuildingsPath);
		    }
		    return Out;
	    });
}

void UMurimTimeWeatherSubsystem::TryPopulateSheltersFromFallbackActor()
{
	if (bLoadedBuildingsFromDisk && ShelterGrid.IsValidCompleteGrid())
	{
		return;
	}
	if (const AMurimCityFallbackDataActor* FallbackActor = CachedFallbackDataActor.Get())
	{
		FallbackActor->ExtractBuildingShelters(BuildingShelters);
		BuildShelterRoofBoxesArray();
	}
}

void UMurimTimeWeatherSubsystem::EnsureShelterDataReady()
{
	if (bShelterDataReady)
	{
		return;
	}
	const FVector4f PrevBounds = ShelterBoundsMinMaxCm;
	if (PendingShelterBuild.IsValid())
	{
		FAsyncShelterBuildResult Built = PendingShelterBuild.Consume();
		BuildingShelters = MoveTemp(Built.BuildingShelters);
		ShelterBoundsMinMaxCm = Built.ShelterBoundsMinMaxCm;
		ShelterGrid = MoveTemp(Built.ShelterGrid);
		ShelterRoofBoxArray = MoveTemp(Built.ShelterRoofBoxArray);
		OpenAirBuildingIds = MoveTemp(Built.OpenAirBuildingIds);
		bLoadedBuildingsFromDisk = Built.bLoadedFromDisk;
		bShelterDataReady = true;
	}
	else
	{
		LoadAndBuildShelterDataSync();
	}
	TryPopulateSheltersFromFallbackActor();
	if (ShelterBoundsMinMaxCm != PrevBounds && CachedMpcInstance)
	{
		BuildMpcSnapshot();
		PushSnapshotToMpc();
	}
}

void UMurimTimeWeatherSubsystem::BuildShelterRoofBoxesArray()
{
	BuildShelterGridAndBoxes(BuildingShelters, ShelterGrid, ShelterRoofBoxArray);
}

#if !UE_BUILD_SHIPPING
bool UMurimTimeWeatherSubsystem::ReloadShelterDataFromPathForTest(const FString& OverrideFullPath)
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	BuildingShelters.Reset();
	bLoadedBuildingsFromDisk =
	    UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BuildingShelters, ShelterBoundsMinMaxCm, OverrideFullPath);
	BuildShelterRoofBoxesArray();
	bShelterDataReady = true;
	return CanActivateCityShelterGrid();
}
#endif

void UMurimTimeWeatherSubsystem::ResetCachedSceneBindings(bool bResetDirtyCounter)
{
	CachedCanopyShaftsActor.Reset();
	CachedFallbackDataActor.Reset();
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		CachedVfxComps[Idx].Reset();
		CachedVfxState[Idx] = FVfxPushCache{};
		bVfxShelterPushed[Idx] = false;
	}
	CachedFlameVfxComps.Reset();
	CachedLocalVfxComps.Reset();
	CachedShelterVolumes.Reset();
	CachedShelterVolumeKeys.Reset();
	CachedLocalFogVolumes.Reset();
	CachedUrbanLights.Reset();
	ShadowUrbanLightIndices.Reset();
	CachedWindowLights.Reset();
	LastWindowLightScale = -1.0f;
	CachedLowTierFillLights.Reset();
	BoundLightKeys.Reset();
	CachedFairWeatherProps.Reset();
	BoundFairWeatherKeys.Reset();
	bFairWeatherPropsOut = true;
	CachedFoliageCrownComps.Reset();
	CachedFoliageCrownKeys.Reset();
	CachedBerths.Reset();
	CachedBerthKeys.Reset();
	ActiveShadowCastingUrbanLights = 0;
	DuskShadowWakeCursor = 0;
	bHasVfxCullCamPos = false;
	LastVfxViewDistScale = -1.0;
	bHasLightCullCamPos = false;
	LastLightCullDistScale = -1.0;
	LampShadowCursor = 0;
	LampShadowWaveProgress = 0;
	bRoomLampIndexDirty = true;
	bHasLastBerthCamLoc = false;
	CachedLocalFogState = FLocalFogCacheState{};
	bHasPushedMotionConfigToMpc = false;
	bHasCheckedCameraShelter = false;
	bHasVfxTrackPose = false;
	bHasAppliedUrbanLighting = false;
	bHasAppliedFlameVfx = false;
	bHasAppliedLocalVfx = false;
	if (bResetDirtyCounter)
	{
		LocalFogDirtyUpdateCount = 0;
		LocalVfxArrayUploadCount = 0;
		LampShadowRefreshCount = 0;
	}
}

void UMurimTimeWeatherSubsystem::Deinitialize()
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	bShelterDataReady = false;
	OpenAirBuildingIds.Reset();
	UseCityTranslucencyGrid(false);
	UseCitySkyOcclusion(false);
	UseCityShadows(false);
	FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(FocusDeactivatedHandle);
	FocusDeactivatedHandle.Reset();
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->OnGraphicsSettingsChanged().Remove(SettingsChangedHandle);
	}
	SettingsChangedHandle.Reset();
	FWorldDelegates::LevelAddedToWorld.Remove(LevelAddedHandle);
	LevelAddedHandle.Reset();

	CachedMpcInstance = nullptr;
	CachedMpcAsset = nullptr;
	CachedSJMotionMpcInstance = nullptr;
	CachedSJMotionMpcAsset = nullptr;
	bCachedIsShuangjinCityWorld = false;
	bHasPushedMpcSnapshot = false;
	bOutputsUpToDate = false;
	bWorldBindingsResolved = false;
	bDeferInitialOutputPush = false;
	bInitialSkyCaptured = false;
	CachedSunLight.Reset();
	CachedMoonLight.Reset();
	CachedSkyLight.Reset();
	CachedPostProcessVolume.Reset();
	CachedHeightFog.Reset();
	CachedSkyAtmosphere.Reset();
	CachedGameMode.Reset();
	CachedDoorRegistry.Reset();
	CachedGhostCamera.Reset();
	ResetCachedSceneBindings(true);

	Super::Deinitialize();
}

void UMurimTimeWeatherSubsystem::CaptureInitialSkyLightIfNeeded()
{
	if (bInitialSkyCaptured)
	{
		return;
	}
	bInitialSkyCaptured = true;
	if (ASkyLight* SkyLight = CachedSkyLight.Get())
	{
		if (USkyLightComponent* SkyComp = SkyLight->GetLightComponent();
		    SkyComp && !SkyComp->IsRealTimeCaptureEnabled())
		{
			SkyComp->RecaptureSky();
		}
	}
}

void UMurimTimeWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ResolveWorldBindings();
	const AMurimGameMode* GM = CachedGameMode.Get();
	if (GM && !GM->HasActorBegunPlay())
	{
		// AMurimGameMode::BeginPlay() immediately runs ValidateAndApplyOnLaunch() then ReturnToTitle() ->
		// EnterTitleScreen(); defer pushing outputs so boot executes a single authoritative lighting/VFX pass.
		bDeferInitialOutputPush = true;
		return;
	}
	bDeferInitialOutputPush = false;
	RefreshSnapshotsAndOutputs(true);
	SyncWorldPauseState();
	CaptureInitialSkyLightIfNeeded();
}

void UMurimTimeWeatherSubsystem::BindSingleWorldActor(AActor* Actor)
{
	if (!Actor)
	{
		return;
	}
	if (AMurimBerthActor* Berth = Cast<AMurimBerthActor>(Actor))
	{
		RegisterBerthActor(Berth);
	}
	else if (AMurimCityFallbackDataActor* FallbackActor = Cast<AMurimCityFallbackDataActor>(Actor))
	{
		CachedFallbackDataActor = FallbackActor;
		if (bShelterDataReady && (!bLoadedBuildingsFromDisk || !ShelterGrid.IsValidCompleteGrid()))
		{
			FallbackActor->ExtractBuildingShelters(BuildingShelters);
			BuildShelterRoofBoxesArray();
		}
	}
	BindWorldActor(Actor);
}

void UMurimTimeWeatherSubsystem::HandleLevelAddedToWorld(ULevel* Level, UWorld* World)
{
	if (!Level || World != GetWorld() || !bWorldBindingsResolved)
	{
		return;
	}
	FStreamedLevelCounts Before;
	Before.UrbanLights = CachedUrbanLights.Num();
	Before.WindowLights = CachedWindowLights.Num();
	Before.LowFills = CachedLowTierFillLights.Num();
	Before.FairProps = CachedFairWeatherProps.Num();
	Before.Flames = CachedFlameVfxComps.Num();
	Before.LocalVfx = CachedLocalVfxComps.Num();
	Before.LocalFogs = CachedLocalFogVolumes.Num();
	Before.Shelters = CachedShelterVolumes.Num();
	Before.FoliageCrowns = CachedFoliageCrownComps.Num();
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		Before.WeatherComps[Idx] = CachedVfxComps[Idx].Get();
	}

	for (AActor* Actor : Level->Actors)
	{
		if (IsValid(Actor))
		{
			BindSingleWorldActor(Actor);
		}
	}
	ApplyStreamedLevelState(Before);
}

void UMurimTimeWeatherSubsystem::SyncStreamedVisualActors(const FStreamedLevelCounts& Before, bool& bOutNeedRefresh)
{
	if (CachedFairWeatherProps.Num() > Before.FairProps && !bFairWeatherPropsOut)
	{
		for (int32 Idx = Before.FairProps; Idx < CachedFairWeatherProps.Num(); ++Idx)
		{
			if (AActor* Actor = CachedFairWeatherProps[Idx].Get())
			{
				Actor->SetActorHiddenInGame(true);
				Actor->SetActorEnableCollision(false);
			}
		}
	}
	if (CachedFoliageCrownComps.Num() > Before.FoliageCrowns && bCitySkyOcclusion)
	{
		for (int32 Idx = Before.FoliageCrowns; Idx < CachedFoliageCrownComps.Num(); ++Idx)
		{
			if (UInstancedStaticMeshComponent* Batch = CachedFoliageCrownComps[Idx].Get();
			    Batch && Batch->bAffectDistanceFieldLighting)
			{
				Batch->SetAffectDistanceFieldLighting(false);
				OpenCrowns.Add(Batch);
			}
		}
	}
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UNiagaraComponent* Comp = CachedVfxComps[Idx].Get();
		if (Comp && Comp != Before.WeatherComps[Idx])
		{
			bOutNeedRefresh = true;
			if (GIsAutomationTesting)
			{
				PushShelterRoofBoxesToVfx(Comp);
				bVfxShelterPushed[Idx] = true;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::ApplyStreamedLevelState(const FStreamedLevelCounts& Before)
{
	bool bNeedRefresh = false;
	SyncStreamedVisualActors(Before, bNeedRefresh);
	if (CachedShelterVolumes.Num() > Before.Shelters)
	{
		bRoomLampIndexDirty = true;
		bHasCheckedCameraShelter = false;
		bNeedRefresh = true;
	}
	if (CachedUrbanLights.Num() > Before.UrbanLights || CachedLowTierFillLights.Num() > Before.LowFills)
	{
		bRoomLampIndexDirty = true;
		bHasAppliedUrbanLighting = false;
		bHasLightCullCamPos = false;
		bNeedRefresh = true;
	}
	if (CachedWindowLights.Num() > Before.WindowLights)
	{
		LastWindowLightScale = -1.0f;
		bNeedRefresh = true;
	}
	if (CachedFlameVfxComps.Num() > Before.Flames)
	{
		bHasAppliedFlameVfx = false;
		bHasVfxCullCamPos = false;
		bNeedRefresh = true;
	}
	if (CachedLocalVfxComps.Num() > Before.LocalVfx)
	{
		bHasAppliedLocalVfx = false;
		bHasVfxCullCamPos = false;
		bNeedRefresh = true;
		if (!bTitleScreenMode || GIsAutomationTesting)
		{
			ResolvePendingBankRunoffBindings();
		}
	}
	if (CachedLocalFogVolumes.Num() > Before.LocalFogs)
	{
		CachedLocalFogState.bValid = false;
		bNeedRefresh = true;
	}
	if (bNeedRefresh && !bDeferInitialOutputPush)
	{
		UpdateCameraShelterAndDistrict();
		UpdateLightingAndVfx(true);
	}
}

void UMurimTimeWeatherSubsystem::ResolveWorldBindings()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	RefreshShuangjinCityWorldFlag();

	if (CachedMpcAsset)
	{
		CachedMpcInstance = World->GetParameterCollectionInstance(CachedMpcAsset);
		bHasPushedMpcSnapshot = false;
	}
	if (CachedSJMotionMpcAsset)
	{
		CachedSJMotionMpcInstance = World->GetParameterCollectionInstance(CachedSJMotionMpcAsset);
	}
	bOutputsUpToDate = false;
	bWorldBindingsResolved = true;
	// Binding again at noon must not bake the clock's intensity or shadow switch into the next night.
	RestoreBaseLights(CachedUrbanLights);
	RestoreBaseLights(CachedWindowLights);
	ResetCachedSceneBindings(false);

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		BindSingleWorldActor(*It);
	}

	CachedGameMode = World->GetAuthGameMode<AMurimGameMode>();
	CachedDoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>();
	if (!CachedGhostCamera.IsValid())
	{
		if (const AMurimGameMode* GM = CachedGameMode.Get())
		{
			CachedGhostCamera = GM->GetGhostCamera();
		}
	}

	if (GIsAutomationTesting)
	{
		for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
		{
			if (UNiagaraComponent* Comp = CachedVfxComps[Idx].Get())
			{
				PushShelterRoofBoxesToVfx(Comp);
				bVfxShelterPushed[Idx] = true;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::BindTaggedLightActor(AActor* Actor)
{
	ULightComponent* LightComp = Actor ? Actor->FindComponentByClass<ULightComponent>() : nullptr;
	if (!LightComp)
	{
		return;
	}
	const FObjectKey LightKey(LightComp);
	if (BoundLightKeys.Contains(LightKey))
	{
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::WindowLight) && AtmosphereProfile.bActive)
	{
		BoundLightKeys.Add(LightKey);
		CachedWindowLights.Add(FCachedLightEntry{LightComp, FMath::Max(LightComp->Intensity, 0.0f)});
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::UrbanLight))
	{
		BoundLightKeys.Add(LightKey);
		FCachedLightEntry Entry;
		Entry.LightComp = LightComp;
		Entry.BaseIntensity = FMath::Max(LightComp->Intensity, 0.0f);
		Entry.MaxDrawDistanceCm = FMath::Max(LightComp->MaxDrawDistance, 0.0f);
		if (const ULocalLightComponent* LocalLight = Cast<ULocalLightComponent>(LightComp))
		{
			Entry.AttenuationRadiusCm = FMath::Max(LocalLight->AttenuationRadius, 0.0f);
		}
		if (LightComp->CastShadows && ActiveShadowCastingUrbanLights < MurimConfigLimits::MaxShadowCastingUrbanLights)
		{
			Entry.bAllowShadow = true;
			++ActiveShadowCastingUrbanLights;
		}
		else
		{
			Entry.bAllowShadow = false;
			LightComp->SetCastShadows(false);
		}
		const int32 LightIdx = CachedUrbanLights.Add(Entry);
		if (Entry.bAllowShadow)
		{
			ShadowUrbanLightIndices.Add(LightIdx);
		}
		bRoomLampIndexDirty = true;
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LowTierInteriorFill) &&
	    CachedLowTierFillLights.Num() < MurimConfigLimits::MaxLowTierInteriorFillLights)
	{
		BoundLightKeys.Add(LightKey);
		FCachedLightEntry Entry;
		Entry.LightComp = LightComp;
		Entry.BaseIntensity = FMath::Max(LightComp->Intensity, 0.0f);
		Entry.bAllowShadow = false;
		LightComp->SetCastShadows(false);
		CachedLowTierFillLights.Add(Entry);
	}
}

bool UMurimTimeWeatherSubsystem::TryBindTaggedEnvironmentActor(AActor* Actor)
{
	if (Actor->Tags.IsEmpty())
	{
		return false;
	}
	if (Actor->ActorHasTag(MurimSceneTags::SunLight))
	{
		CachedSunLight = Cast<ADirectionalLight>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::MoonLight))
	{
		CachedMoonLight = Cast<ADirectionalLight>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::HeightFog))
	{
		CachedHeightFog = Cast<AExponentialHeightFog>(Actor);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::CanopyShafts))
	{
		CachedCanopyShaftsActor = Actor;
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return true;
	}
	return false;
}

bool UMurimTimeWeatherSubsystem::TryBindSceneEnvironmentActor(AActor* Actor)
{
	if (TryBindTaggedEnvironmentActor(Actor))
	{
		return true;
	}
	if (ASkyLight* SkyLight = Cast<ASkyLight>(Actor))
	{
		CachedSkyLight = SkyLight;
		return true;
	}
	if (ASkyAtmosphere* SkyAtmosphere = Cast<ASkyAtmosphere>(Actor))
	{
		CachedSkyAtmosphere = SkyAtmosphere->GetComponent();
		return true;
	}
	if (APostProcessVolume* Ppv = Cast<APostProcessVolume>(Actor))
	{
		if (Ppv->bUnbound && Ppv->bEnabled)
		{
			CachedPostProcessVolume = Ppv;
		}
		return true;
	}
	if (AMurimGhostCamera* GhostCam = Cast<AMurimGhostCamera>(Actor))
	{
		CachedGhostCamera = GhostCam;
		return true;
	}
	if (AMurimInteriorShelterVolume* ShelterVol = Cast<AMurimInteriorShelterVolume>(Actor))
	{
		RegisterShelterVolume(ShelterVol);
		return true;
	}
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return true;
	}
	return false;
}

void UMurimTimeWeatherSubsystem::CollectFoliageCrownComponents(AActor* Actor)
{
	if (!Actor || Actor->IsA<ANiagaraActor>() || Actor->IsA<ALight>() || Actor->IsA<AMurimDoorActor>() ||
	    Actor->IsA<AMurimBerthActor>() || Actor->IsA<AMurimInteriorShelterVolume>())
	{
		return;
	}
	TInlineComponentArray<UInstancedStaticMeshComponent*> Batches(Actor);
	for (UInstancedStaticMeshComponent* const Batch : Batches)
	{
		const FObjectKey BatchKey(Batch);
		if (!Batch || CachedFoliageCrownKeys.Contains(BatchKey))
		{
			continue;
		}
		for (int32 Slot = 0; Slot < Batch->GetNumMaterials(); ++Slot)
		{
			if (const UMaterialInterface* const Material = Batch->GetMaterial(Slot);
			    Material && IsFoliageCrownMaterialName(Material->GetFName()))
			{
				CachedFoliageCrownKeys.Add(BatchKey);
				CachedFoliageCrownComps.Add(Batch);
				break;
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::BindWorldActor(AActor* Actor)
{
	if (!Actor || TryBindSceneEnvironmentActor(Actor))
	{
		return;
	}
	if (!Actor->Tags.IsEmpty())
	{
		if (Actor->ActorHasTag(MurimSceneTags::FairWeather))
		{
			const FObjectKey PropKey(Actor);
			if (!BoundFairWeatherKeys.Contains(PropKey))
			{
				BoundFairWeatherKeys.Add(PropKey);
				CachedFairWeatherProps.Add(Actor);
			}
			return;
		}
		if (IsLocalLight(*Actor))
		{
			BindTaggedLightActor(Actor);
			return;
		}
		if (Actor->ActorHasTag(MurimSceneTags::HearthFlameVfx) || Actor->ActorHasTag(MurimSceneTags::BeaconFlameVfx))
		{
			if (UNiagaraComponent* Comp = GetNiagaraComponentFast(Actor))
			{
				const bool bAlreadyAdded = CachedFlameVfxComps.ContainsByPredicate([Comp](const FFlameVfxEntry& Entry)
				                                                                   { return Entry.Comp.Get() == Comp; });
				if (!bAlreadyAdded)
				{
					FFlameVfxEntry Entry;
					Entry.Comp = Comp;
					Entry.bIsBeacon = Actor->ActorHasTag(MurimSceneTags::BeaconFlameVfx);
					CachedFlameVfxComps.Add(Entry);
				}
			}
			return;
		}
		for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
		{
			if (Actor->ActorHasTag(GetVfxSceneTag(Idx)))
			{
				CachedVfxComps[Idx] = GetNiagaraComponentFast(Actor);
				CachedVfxState[Idx] = FVfxPushCache{};
				bVfxShelterPushed[Idx] = false;
				return;
			}
		}
	}

	if (TryBindLocalVfxActor(Actor))
	{
		return;
	}
	CollectFoliageCrownComponents(Actor);
}

namespace
{
bool TryResolveLocalVfxKindCStr(const TCHAR* NameCStr, uint8& OutKindRaw)
{
	struct FKindMatch
	{
		const TCHAR* Token;
		uint8 KindRaw;
	};
	static constexpr FKindMatch Table[] = {
	    {TEXT("SJ_Floaters"), 0}, {TEXT("SJFloaters"), 0}, {TEXT("SJ_Chimney"), 1}, {TEXT("SJChimney"), 1},
	    {TEXT("SJ_Cooking"), 2},  {TEXT("SJCooking"), 2},  {TEXT("SJ_Incense"), 3}, {TEXT("SJIncense"), 3},
	    {TEXT("SJ_Dust"), 4},     {TEXT("SJDust"), 4},     {TEXT("SJ_Drip"), 5},    {TEXT("SJDrip"), 5},
	    {TEXT("SJ_Drain"), 6},    {TEXT("SJDrain"), 6},    {TEXT("SJ_Splash"), 7},  {TEXT("SJSplash"), 7},
	};
	for (const FKindMatch& Entry : Table)
	{
		if (FCString::Stristr(NameCStr, Entry.Token) != nullptr)
		{
			OutKindRaw = Entry.KindRaw;
			return true;
		}
	}
	return false;
}
} // namespace

bool UMurimTimeWeatherSubsystem::TryResolveLocalVfxKind(const FString& NameStr, ESJLocalVfxKind& OutKind)
{
	uint8 KindRaw = 0;
	if (TryResolveLocalVfxKindCStr(*NameStr, KindRaw))
	{
		OutKind = static_cast<ESJLocalVfxKind>(KindRaw);
		return true;
	}
	return false;
}

bool UMurimTimeWeatherSubsystem::TryResolveLocalVfxKindFromName(FName Name, ESJLocalVfxKind& OutKind)
{
	TCHAR Buf[FName::StringBufferSize];
	Name.ToString(Buf);
	uint8 KindRaw = 0;
	if (TryResolveLocalVfxKindCStr(Buf, KindRaw))
	{
		OutKind = static_cast<ESJLocalVfxKind>(KindRaw);
		return true;
	}
	return false;
}

void UMurimTimeWeatherSubsystem::TightenLocalVfxBounds(UNiagaraComponent& Comp, ESJLocalVfxKind Kind)
{
	if (const UNiagaraSystem* Asset = Comp.GetAsset(); Asset && Asset->GetFName().ToString().Contains(TEXT("BankRunoff")))
	{
		return;
	}
	const TArray<FVector> Locations =
	    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(&Comp, MurimNiagaraParams::SourceLocations);
	if (Locations.IsEmpty())
	{
		return;
	}
	const TArray<FVector> Extents =
	    UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector(&Comp, MurimNiagaraParams::SourceExtents);
	const FVector Origin = Comp.GetComponentLocation();
	FBox LocalBox(ForceInit);
	for (int32 Idx = 0; Idx < Locations.Num(); ++Idx)
	{
		const FVector Half = Extents.IsValidIndex(Idx) ? Extents[Idx].GetAbs() : FVector(30.0);
		const FVector Rel = Locations[Idx] - Origin;
		LocalBox += (Rel - Half);
		LocalBox += (Rel + Half);
	}
	if (!LocalBox.IsValid)
	{
		return;
	}
	static constexpr double KindPads[][3] = {
	    {400.0, 400.0, 100.0}, // Floaters
	    {500.0, 500.0, 900.0}, // Chimney
	    {250.0, 250.0, 400.0}, // Cooking
	    {150.0, 150.0, 250.0}, // Incense
	    {200.0, 200.0, 200.0}, // Dust
	    {200.0, 200.0, 600.0}, // Drip
	    {300.0, 300.0, 400.0}, // Drain
	    {200.0, 200.0, 200.0}, // Splash
	};
	const int32 KindIdx = static_cast<int32>(Kind);
	const FVector Pad = (KindIdx >= 0 && KindIdx < static_cast<int32>(UE_ARRAY_COUNT(KindPads)))
	                        ? FVector(KindPads[KindIdx][0], KindPads[KindIdx][1], KindPads[KindIdx][2])
	                        : FVector(300.0, 300.0, 400.0);
	Comp.SetSystemFixedBounds(LocalBox.ExpandBy(Pad));
}

bool UMurimTimeWeatherSubsystem::TryBindLocalVfxActor(AActor* Actor)
{
	// Filter to ANiagaraActor in shipped maps (never scan 1,185 ISMCs on batch containers!), while allowing
	// test harnesses that attach UNiagaraComponent directly onto a SJ_*-tagged plain AActor.
	ESJLocalVfxKind MatchedKind = ESJLocalVfxKind::Floaters;
	auto MatchAnyTag = [&MatchedKind](const TArray<FName>& Tags) -> bool
	{
		for (const FName& Tag : Tags)
		{
			if (TryResolveLocalVfxKindFromName(Tag, MatchedKind))
			{
				return true;
			}
		}
		return false;
	};

	UNiagaraComponent* Comp = nullptr;
	bool bMatched = MatchAnyTag(Actor->Tags);
	if (ANiagaraActor* NiagaraActor = Cast<ANiagaraActor>(Actor))
	{
		Comp = NiagaraActor->GetNiagaraComponent();
		if (!bMatched && Comp && Comp->GetAsset())
		{
			bMatched = TryResolveLocalVfxKindFromName(Comp->GetAsset()->GetFName(), MatchedKind);
		}
	}
	else if (bMatched)
	{
		Comp = Actor->FindComponentByClass<UNiagaraComponent>();
	}
	if (!bMatched || !Comp)
	{
		return false;
	}
	const bool bAlreadyAdded = CachedLocalVfxComps.ContainsByPredicate([Comp](const FLocalVfxEntry& Entry)
	                                                                   { return Entry.Comp.Get() == Comp; });
	if (!bAlreadyAdded)
	{
		FLocalVfxEntry Entry;
		Entry.Comp = Comp;
		Entry.Kind = MatchedKind;
		if (AtmosphereProfile.bActive && MatchedKind == ESJLocalVfxKind::Drain &&
		    (!bTitleScreenMode || GIsAutomationTesting))
		{
			BindCrossingsBankRunoff(Comp);
			Entry.bBankRunoffChecked = true;
		}
		TightenLocalVfxBounds(*Comp, MatchedKind);
		CachedLocalVfxComps.Add(Entry);
	}
	return true;
}

void UMurimTimeWeatherSubsystem::ResolvePendingBankRunoffBindings()
{
	if (!AtmosphereProfile.bActive)
	{
		return;
	}
	for (FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		if (Entry.Kind == ESJLocalVfxKind::Drain && !Entry.bBankRunoffChecked)
		{
			Entry.bBankRunoffChecked = true;
			if (UNiagaraComponent* Comp = Entry.Comp.Get())
			{
				BindCrossingsBankRunoff(Comp);
			}
		}
	}
}

void UMurimTimeWeatherSubsystem::PushShelterRoofBoxesToVfx(UNiagaraComponent* Comp)
{
	if (!Comp)
	{
		return;
	}
	EnsureShelterDataReady();
	if (!ShelterGrid.IsValidCompleteGrid() || ShelterRoofBoxArray.IsEmpty())
	{
		return;
	}
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayVector4(Comp, MurimNiagaraParams::ShelterRoofBoxes,
	                                                                  MakeArrayView(ShelterRoofBoxArray));
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterCells,
	                                                                ShelterGrid.GetCells());
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(Comp, MurimNiagaraParams::ShelterIndices,
	                                                                ShelterGrid.GetIndices());
}

void UMurimTimeWeatherSubsystem::UploadBatchedLocalVfxSites(UNiagaraComponent* Comp, const TArray<FVector>& LocationsCm,
                                                            const TArray<FVector>& ExtentsCm)
{
	if (!Comp || LocationsCm.IsEmpty() || LocationsCm.Num() != ExtentsCm.Num())
	{
		return;
	}
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayPosition(Comp, MurimNiagaraParams::SourceLocations,
	                                                                   LocationsCm);
	UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayVector(Comp, MurimNiagaraParams::SourceExtents,
	                                                                 ExtentsCm);
	++LocalVfxArrayUploadCount;
}

int32 UMurimTimeWeatherSubsystem::GetTotalBatchedLocalVfxSiteCount() const
{
	int32 Total = 0;
	for (const FLocalVfxEntry& Entry : CachedLocalVfxComps)
	{
		if (UNiagaraComponent* Comp = Entry.Comp.Get())
		{
			const int32 Count = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayPosition(
			                        Comp, MurimNiagaraParams::SourceLocations)
			                        .Num();
			Total += FMath::Max(Count, 1);
		}
	}
	return Total;
}

void UMurimTimeWeatherSubsystem::StepMotionModelLive(float DeltaTime)
{
	const FMurimWorldEnvironmentSnapshot& EnvSnap = WeatherModel.GetSnapshot();
	FMurimMotionStepInput MotionInput;
	MotionInput.TotalTicks = static_cast<int64>(ClockModel.GetTotalTicks());
	MotionInput.SubTickAlpha = ClockModel.GetSubTickAlpha();
	MotionInput.LiveDeltaSec = static_cast<double>(DeltaTime);
	MotionInput.RainIntensity = EnvSnap.RainIntensity;
	MotionInput.WindGust = EnvSnap.WindGustStrength;
	MotionInput.bRainAllowedInSeason = (ClockModel.GetSeason() != EMurimSeason::Winter);
	MotionInput.bPaused = ClockModel.IsPaused();
	MotionModel.StepLive(MotionInput);
}

void UMurimTimeWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bTitleScreenMode)
	{
		return;
	}

	if (UMurimDoorRegistrySubsystem* DoorRegistry = ResolveDoorRegistryCached())
	{
		StepDoors(*DoorRegistry, DeltaTime);
	}

	UpdateCameraShelterAndDistrict();
	StepIndoorExposure(DeltaTime);
	UpdateUrbanLightDrawDistanceCulling(false);
	StepDuskShadowWake();
	StepLampShadowRefresh(DeltaTime);

	const uint64 TicksAdvanced = ClockModel.Step(static_cast<double>(DeltaTime));
	if (TicksAdvanced > 0 || !bOutputsUpToDate)
	{
		WeatherModel.Update(ClockModel, TicksAdvanced);
	}
	StepMotionModelLive(DeltaTime);

	if (!ClockModel.IsPaused())
	{
		StepRegisteredBerths();
		PushMotionSnapshotToMpc();
	}

	if (TicksAdvanced == 0 && bOutputsUpToDate)
	{
		if (!ClockModel.IsPaused())
		{
			UpdateFrustumTrackedVfxLocations();
			UpdateVfxDistanceCulling(false);
		}
		return;
	}

	RefreshTickOutputs(!bOutputsUpToDate);
	if (TicksAdvanced > 0)
	{
		TimeWeatherChangedDelegate.Broadcast();
	}
}

TStatId UMurimTimeWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimTimeWeatherSubsystem, STATGROUP_Tickables);
}

void UMurimTimeWeatherSubsystem::ResetPlaceAndView()
{
	DistrictModel.ResetToSessionStart();
	MotionModel.Reset();
	ActiveDistrict = DistrictModel.GetCurrentDistrict();
	LastCameraShelterAlpha = 0.0f;
	// The title does not tick, so an eye left adapted to a room would never recover.
	bCameraInsideBuilding = false;
	IndoorExposure01 = 0.0f;
	RoomLampLux = RoomLampLuxTarget = FLinearColor::Black;
	LampShadowEyeCm = FVector(UE_BIG_NUMBER);
	LampShadowAge = 0.0f;
	LampShadowRefreshes = 0;
	LampShadowCursor = 0;
	LampShadowWaveProgress = 0;
	bHasVfxCullCamPos = false;
	LastVfxViewDistScale = -1.0;
	bHasLightCullCamPos = false;
	LastLightCullDistScale = -1.0;
	bHasLastBerthCamLoc = false;
}

void UMurimTimeWeatherSubsystem::ConfigureTitleScreenModels()
{
	bTitleScreenMode = true;
	bMenuOpen = false;
	bPausedBeforeMenu = false;
	ClockModel.ConfigureForTitleScreen();
	WeatherModel.ConfigureForTitleScreen(ClockModel);
	ResetPlaceAndView();
}

void UMurimTimeWeatherSubsystem::EnterTitleScreen()
{
	ConfigureTitleScreenModels();
	bDeferInitialOutputPush = false;
	if (bWorldBindingsResolved)
	{
		RefreshSnapshotsAndOutputs(true);
		SyncWorldPauseState();
		CaptureInitialSkyLightIfNeeded();
	}
	else
	{
		BuildMpcSnapshot();
	}
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::StartNewSession(uint64 WorldSeedOverride)
{
	bTitleScreenMode = false;
	bDeferInitialOutputPush = false;
	bMenuOpen = false;
	bPausedBeforeMenu = false;

	EnsureShelterDataReady();
	ResolvePendingBankRunoffBindings();

	if (WorldSeedOverride != 0ULL)
	{
		ActiveWorldSeed = WorldSeedOverride;
	}
	else if (bHasForcedSeed)
	{
		ActiveWorldSeed = ForcedSeedValue;
	}
	else
	{
		ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
	}

	ClockModel.ResetToSessionStart();
	WeatherModel.ResetToSessionStart(ActiveWorldSeed, ClockModel.GetNormalizedTimeOfDay());
	ResetPlaceAndView();
	RefreshSnapshotsAndOutputs();
	SyncWorldPauseState();
	CaptureInitialSkyLightIfNeeded();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::TogglePause()
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.TogglePause();
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetPaused(bool bInPaused)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetPaused(bInPaused);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

uint64 UMurimTimeWeatherSubsystem::PreviewPassTimeDeltaTicks(EMurimPassTimePreset Preset, int32 CustomHours) const
{
	return ClockModel.ComputePassTimeDeltaTicks(Preset, CustomHours);
}

void UMurimTimeWeatherSubsystem::ExecutePassTime(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (bTitleScreenMode)
	{
		return;
	}
	const uint64 DeltaTicks = ClockModel.ComputePassTimeDeltaTicks(Preset, CustomHours);
	WeatherModel.AdvanceForPassTime(ClockModel, DeltaTicks);
	if (auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>())
	{
		Lane->OnTimeJump();
	}
	const FMurimWorldEnvironmentSnapshot& DestSnap = WeatherModel.GetSnapshot();
	MotionModel.OnPassTimeSkip(static_cast<int64>(ClockModel.GetTotalTicks()), DestSnap.RainIntensity,
	                           DestSnap.WindGustStrength, ClockModel.GetSeason() != EMurimSeason::Winter);
	StepRegisteredBerths(true);
	RefreshSnapshotsAndOutputs(true);
	DeactivateInactiveWeatherVfx();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::PauseForSystemMenu()
{
	if (bTitleScreenMode || bMenuOpen)
	{
		return;
	}
	bPausedBeforeMenu = ClockModel.IsPaused();
	bMenuOpen = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::RestoreFromSystemMenu()
{
	if (!bMenuOpen)
	{
		return;
	}
	bMenuOpen = false;
	if (!bTitleScreenMode)
	{
		ClockModel.SetPaused(bPausedBeforeMenu);
		WeatherModel.Update(ClockModel, 0);
		RefreshSnapshotsAndOutputs(false);
		SyncWorldPauseState();
		TimeWeatherChangedDelegate.Broadcast();
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationFocusLost()
{
	if (bTitleScreenMode)
	{
		return;
	}
	// Non-stacking focus-loss guard: do not overwrite bPausedBeforeMenu while a system/modal menu is already open.
	if (!bMenuOpen)
	{
		bPausedBeforeMenu = true;
	}
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs(false);
	SyncWorldPauseState();
	TimeWeatherChangedDelegate.Broadcast();
}

bool UMurimTimeWeatherSubsystem::IsLowTierIndirectBounceActive() const
{
	static IConsoleVariable* const LumenAllow =
	    IConsoleManager::Get().FindConsoleVariable(TEXT("r.Lumen.DiffuseIndirect.Allow"));
	if (LumenAllow)
	{
		return LumenAllow->GetInt() <= 0;
	}
	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		return Settings->GetGraphicsQualityPreset() == EMurimGraphicsQualityPreset::Low;
	}
	return false;
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::SetForcedSeed(uint64 InForcedSeed)
{
	bHasForcedSeed = true;
	ForcedSeedValue = InForcedSeed;
	ActiveWorldSeed = InForcedSeed;
}

void UMurimTimeWeatherSubsystem::ClearForcedSeed()
{
	bHasForcedSeed = false;
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
}

void UMurimTimeWeatherSubsystem::AdvanceTimeTicks(uint64 TicksToAdvance)
{
	if (ClockModel.IsPaused() || TicksToAdvance == 0)
	{
		return;
	}
	const double StepSec = ClockConfig.BaseTickSeconds;
	for (uint64 Idx = 0; Idx < TicksToAdvance; ++Idx)
	{
		const uint64 Stepped = ClockModel.Step(StepSec);
		WeatherModel.Update(ClockModel, Stepped);
	}
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceClockState(int32 Year, EMurimSeason Season, int32 DayOfSeason, int32 TickInDay)
{
	FMurimClockConfig OverrideCfg = ClockConfig;
	OverrideCfg.InitialYear = FMath::Clamp(Year, 1, 9999);
	OverrideCfg.InitialSeasonIndex = static_cast<int32>(Season);
	OverrideCfg.InitialDayOfSeason = FMath::Clamp(DayOfSeason, 1, ClockConfig.DaysPerSeason);
	OverrideCfg.InitialTickInDay = FMath::Clamp(TickInDay, 0, ClockConfig.TicksPerGameDay - 1);

	const bool bKeepPaused = ClockModel.IsPaused();
	ClockModel.Configure(OverrideCfg);
	ClockModel.SetPaused(bKeepPaused);
	if (auto* Lane = GetWorld()->GetSubsystem<UMurimResidentLaneSubsystem>())
	{
		Lane->OnTimeJump();
	}
	WeatherModel.SyncAfterClockOverride(ClockModel);
	RefreshSnapshotsAndOutputs();
	SyncWorldPauseState();
	DeactivateInactiveWeatherVfx();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceWeather(EMurimWeatherState TargetState, bool bImmediate)
{
	if (bImmediate)
	{
		WeatherModel.ForceWeatherImmediate(TargetState);
		WeatherModel.SyncAfterClockOverride(ClockModel);
	}
	else
	{
		WeatherModel.ForceWeatherTransition(TargetState);
		WeatherModel.Update(ClockModel, 0);
	}
	RefreshSnapshotsAndOutputs();
	if (bImmediate)
	{
		DeactivateInactiveWeatherVfx();
	}
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetLampTestWeights(TOptional<float> Emission, TOptional<float> Spill)
{
	LampTestEmission = Emission;
	LampTestSpill = Spill;
	PushSnapshotToMpc();
	bHasAppliedUrbanLighting = false;
	UpdateUrbanAndLowTierLighting(CachedMpcSnapshot.UrbanLightWeight, true);
}

bool UMurimTimeWeatherSubsystem::ReadLampTestWeights(float& Emission, float& Spill) const
{
	Spill = LastAppliedUrbanLightWeight;
	return bHasAppliedUrbanLighting && CachedMpcInstance &&
	       CachedMpcInstance->GetScalarParameterValue(MurimMpcParams::UrbanLightWeight, Emission);
}

const ULightComponent* UMurimTimeWeatherSubsystem::FindUrbanLightAt(const FVector& PositionCm) const
{
	for (const FCachedLightEntry& Entry : CachedUrbanLights)
	{
		const ULightComponent* Light = Entry.LightComp.Get();
		if (Light && Light->GetComponentLocation().Equals(PositionCm, 1.0))
		{
			return Light;
		}
	}
	return nullptr;
}

UNiagaraComponent* UMurimTimeWeatherSubsystem::GetBoundVfxComponent(FName SceneTag) const
{
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (SceneTag == GetVfxSceneTag(Idx))
		{
			return CachedVfxComps[Idx].Get();
		}
	}
	return nullptr;
}
#endif

void UMurimTimeWeatherSubsystem::RefreshSnapshotsAndOutputs(bool bForceImmediate)
{
	if (bForceImmediate)
	{
		bHasCheckedCameraShelter = false;
	}
	UpdateCameraShelterAndDistrict();
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	PushMotionSnapshotToMpc();
	UpdateLightingAndVfx(bForceImmediate);
	bOutputsUpToDate = true;
}

void UMurimTimeWeatherSubsystem::RefreshTickOutputs(bool bForceImmediate)
{
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	if (ClockModel.IsPaused())
	{
		PushMotionSnapshotToMpc();
	}
	UpdateLightingAndVfx(bForceImmediate);
	bOutputsUpToDate = true;
}

void UMurimTimeWeatherSubsystem::BuildMpcSnapshot()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	CachedMpcSnapshot.TimeOfDay01 = static_cast<float>(S.TimeOfDay01);
	CachedMpcSnapshot.SeasonIndex = static_cast<float>(S.SeasonIndex);
	CachedMpcSnapshot.SeasonProgress = static_cast<float>(S.SeasonProgress);
	CachedMpcSnapshot.Wetness = static_cast<float>(S.Wetness);
	CachedMpcSnapshot.SnowCover = static_cast<float>(S.SnowCover);
	CachedMpcSnapshot.FrostLevel = static_cast<float>(S.FrostLevel);
	CachedMpcSnapshot.MistDensity = static_cast<float>(S.MistDensity);
	CachedMpcSnapshot.CloudCoverage = static_cast<float>(S.CloudCoverage);
	CachedMpcSnapshot.WindStrength = static_cast<float>(S.WindStrength);
	CachedMpcSnapshot.WindTime = static_cast<float>(S.WindTime);
	CachedMpcSnapshot.DeciduousBareness = static_cast<float>(S.DeciduousBareness);
	CachedMpcSnapshot.SpringBlossomWeight = static_cast<float>(S.SpringBlossomWeight);
	CachedMpcSnapshot.RainIntensity = static_cast<float>(S.RainIntensity);
	CachedMpcSnapshot.SnowIntensity = static_cast<float>(S.SnowIntensity);
	CachedMpcSnapshot.AutumnLeafFallActive = static_cast<float>(S.AutumnLeafFallActive);
	CachedMpcSnapshot.SimulationPaused = S.bSimulationPaused ? 1.0f : 0.0f;
	CachedMpcSnapshot.PuddleFill = static_cast<float>(S.PuddleFill);

	const EMurimWeatherState ActiveWeather = WeatherModel.GetDisplayWeather();
	// In the two-crossing city snow and runoff follow the simulation. Only immediate weather
	// fixtures saturate the ground at onset. Preserve the original map's precipitation boosts.
	if (!AtmosphereProfile.bActive && ClockModel.GetSeason() == EMurimSeason::Winter &&
	    (ActiveWeather == EMurimWeatherState::Snow || S.SnowIntensity > 0.05))
	{
		const float SnowDrive = FMath::Clamp(static_cast<float>(S.SnowIntensity), 0.0f, 1.0f);
		CachedMpcSnapshot.SnowCover = FMath::Max(CachedMpcSnapshot.SnowCover, FMath::Lerp(0.85f, 1.0f, SnowDrive));
	}
	else if (!AtmosphereProfile.bActive && ClockModel.GetSeason() != EMurimSeason::Winter &&
	         (ActiveWeather == EMurimWeatherState::Rain || S.RainIntensity > 0.05))
	{
		const float RainDrive = FMath::Clamp(static_cast<float>(S.RainIntensity), 0.0f, 1.0f);
		CachedMpcSnapshot.Wetness = FMath::Max(CachedMpcSnapshot.Wetness, FMath::Lerp(0.90f, 1.0f, RainDrive));
		CachedMpcSnapshot.PuddleFill = FMath::Max(CachedMpcSnapshot.PuddleFill, FMath::Lerp(0.75f, 1.0f, RainDrive));
	}
	CachedMpcSnapshot.MorningMistWeight = static_cast<float>(S.MorningMistWeight);
	CachedMpcSnapshot.SunbeamIntensity = static_cast<float>(S.SunbeamIntensity);
	CachedMpcSnapshot.WarmFloraActivity = static_cast<float>(S.WarmFloraActivity);
	CachedMpcSnapshot.WarmFloraYellowing = static_cast<float>(S.WarmFloraYellowing);
	CachedMpcSnapshot.BlossomPetalWeight = static_cast<float>(S.BlossomPetalWeight);
	CachedMpcSnapshot.SunlitMoteWeight = static_cast<float>(S.SunlitMoteWeight);
	CachedMpcSnapshot.FireflyWeight = static_cast<float>(S.FireflyWeight);
	CachedMpcSnapshot.WindGustStrength = IsShuangjinCityWorld()
	                                         ? static_cast<float>(MotionModel.GetSnapshot().Gust012[2])
	                                         : static_cast<float>(S.WindGustStrength);
	CachedMpcSnapshot.UrbanLightWeight = static_cast<float>(S.UrbanLightWeight);

	CachedMpcSnapshot.WindDirection =
	    FLinearColor(static_cast<float>(S.WindDirection.X), static_cast<float>(S.WindDirection.Y), 0.0f, 0.0f);
	CachedMpcSnapshot.SunDirection = ToLinearColor(S.SunDirection);
	CachedMpcSnapshot.MoonDirection = ToLinearColor(S.MoonDirection);
	CachedMpcSnapshot.SeasonalFoliageTint = FLinearColor(S.SeasonalFoliageTint.R, S.SeasonalFoliageTint.G,
	                                                     S.SeasonalFoliageTint.B, S.SeasonalFoliageTint.A);
	CachedMpcSnapshot.ShelterBoundsMinMax = FLinearColor(ShelterBoundsMinMaxCm.X, ShelterBoundsMinMaxCm.Y,
	                                                     ShelterBoundsMinMaxCm.Z, ShelterBoundsMinMaxCm.W);
}

void UMurimTimeWeatherSubsystem::PushSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedMpcInstance;
	if (!Mpc)
	{
		return;
	}

	const bool bForce = !bHasPushedMpcSnapshot;
	float PaperWeight = CachedMpcSnapshot.UrbanLightWeight;
#if !UE_BUILD_SHIPPING
	PaperWeight = LampTestEmission.Get(PaperWeight);
#endif
	for (const FMpcScalarField& Entry : MpcScalarFields)
	{
		SetMpcScalarIfChanged(Mpc, *Entry.ParamName, CachedMpcSnapshot.*Entry.Field, LastPushedMpcSnapshot.*Entry.Field,
		                      bForce);
	}
	SetMpcScalarIfChanged(Mpc, MurimMpcParams::UrbanLightWeight, PaperWeight, LastPushedMpcSnapshot.UrbanLightWeight,
	                      bForce);
	for (const FMpcVectorField& Entry : MpcVectorFields)
	{
		SetMpcVectorIfChanged(Mpc, *Entry.ParamName, CachedMpcSnapshot.*Entry.Field, LastPushedMpcSnapshot.*Entry.Field,
		                      bForce);
	}
	bHasPushedMpcSnapshot = true;
}

void UMurimTimeWeatherSubsystem::RegisterShelterVolume(AMurimInteriorShelterVolume* Volume)
{
	if (!Volume)
	{
		return;
	}
	const FBox Bounds = ComputeShelterWorldBounds(*Volume);
	const FObjectKey Key(Volume);
	if (CachedShelterVolumeKeys.Contains(Key))
	{
		for (FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
		{
			if (Entry.Volume.Get() == Volume)
			{
				Entry.WorldBounds = Bounds;
				bRoomLampIndexDirty = true;
				return;
			}
		}
	}
	CachedShelterVolumeKeys.Add(Key);
	CachedShelterVolumes.Add(FCachedShelterVolumeEntry{Volume, Bounds, 0.0, {}});
	bRoomLampIndexDirty = true;
	bHasCheckedCameraShelter = false;
}

void UMurimTimeWeatherSubsystem::UnregisterShelterVolume(AMurimInteriorShelterVolume* Volume)
{
	if (Volume)
	{
		CachedShelterVolumeKeys.Remove(FObjectKey(Volume));
	}
	CachedShelterVolumes.RemoveAll([Volume](const FCachedShelterVolumeEntry& Entry)
	                               { return !Entry.Volume.IsValid() || Entry.Volume.Get() == Volume; });
	bRoomLampIndexDirty = true;
	bHasCheckedCameraShelter = false;
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::ResetShelterDataForDeferredTest()
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild.Reset();
	}
	bShelterDataReady = false;
	ShelterGrid = FMurimShelterGrid();
	ShelterRoofBoxArray.Reset();
	OpenAirBuildingIds.Reset();
	ShelterBoundsMinMaxCm = FVector4f(0.0f, 0.0f, 0.0f, 0.0f);
}

void UMurimTimeWeatherSubsystem::BeginAsyncShelterGridPreloadForTest()
{
	DispatchAsyncShelterGridPreload();
}
#endif

void UMurimTimeWeatherSubsystem::RegisterBerthActor(AMurimBerthActor* Berth)
{
	if (!Berth)
	{
		return;
	}
	const FObjectKey Key(Berth);
	if (!CachedBerthKeys.Contains(Key))
	{
		CachedBerthKeys.Add(Key);
		CachedBerths.Add(Berth);
	}
}

void UMurimTimeWeatherSubsystem::UnregisterBerthActor(AMurimBerthActor* Berth)
{
	if (Berth)
	{
		CachedBerthKeys.Remove(FObjectKey(Berth));
		CachedBerths.RemoveAll([Berth](const TWeakObjectPtr<AMurimBerthActor>& Ptr)
		                       { return !Ptr.IsValid() || Ptr.Get() == Berth; });
	}
}

void UMurimTimeWeatherSubsystem::RefreshShuangjinCityWorldFlag()
{
	bCachedIsShuangjinCityWorld = false;
	if (const UWorld* World = GetWorld())
	{
		bCachedIsShuangjinCityWorld = World->GetMapName().Contains(TEXT("L_Shuangjin"), ESearchCase::IgnoreCase);
	}
}

bool UMurimTimeWeatherSubsystem::IsShuangjinCityWorld() const
{
#if !UE_BUILD_SHIPPING
	if (ForcedShuangjinCityMode.IsSet())
	{
		return ForcedShuangjinCityMode.GetValue();
	}
#endif
	return bCachedIsShuangjinCityWorld;
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::SetForceShuangjinCityModeForTest(TOptional<bool> bForceCityMode)
{
	ForcedShuangjinCityMode = bForceCityMode;
	RefreshSnapshotsAndOutputs();
}

bool UMurimTimeWeatherSubsystem::RebuildShelterGridFromShelters(const TArray<FMurimBuildingShelterSpec>& InShelters)
{
	if (PendingShelterBuild.IsValid())
	{
		PendingShelterBuild.Wait();
		PendingShelterBuild = TFuture<FAsyncShelterBuildResult>();
	}
	BuildingShelters = InShelters;
	BuildShelterRoofBoxesArray();
	bShelterDataReady = true;
	bHasCheckedCameraShelter = false;
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (UNiagaraComponent* Comp = CachedVfxComps[Idx].Get())
		{
			PushShelterRoofBoxesToVfx(Comp);
			bVfxShelterPushed[Idx] = true;
		}
	}
	return ShelterGrid.IsValidCompleteGrid();
}
#endif

void UMurimTimeWeatherSubsystem::PushMotionSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedSJMotionMpcInstance;
	if (!Mpc)
	{
		return;
	}
	const FMurimMotionSnapshot& MS = MotionModel.GetSnapshot();
	const float PhaseSecF = static_cast<float>(MS.PhaseSec);
	const float RunoffF = static_cast<float>(MS.Runoff01);
	const FLinearColor GustCol(static_cast<float>(MS.Gust012[0]), static_cast<float>(MS.Gust012[1]),
	                           static_cast<float>(MS.Gust012[2]),
	                           AtmosphereProfile.bActive && IsLowTierIndirectBounceActive() ? 1.0f : 0.0f);

	SetMpcScalarIfChanged(Mpc, MurimSJMotionMpcParams::PhaseSec, PhaseSecF, LastPushedMotionPhaseSec,
	                      !bHasPushedMotionConfigToMpc);
	SetMpcScalarIfChanged(Mpc, MurimSJMotionMpcParams::Runoff01, RunoffF, LastPushedMotionRunoff01,
	                      !bHasPushedMotionConfigToMpc);
	SetMpcVectorIfChanged(Mpc, MurimSJMotionMpcParams::Gust012, GustCol, LastPushedMotionGust012,
	                      !bHasPushedMotionConfigToMpc);

	if (bHasPushedMotionConfigToMpc)
	{
		return;
	}
	const FMurimMotionConfig& MC = MotionModel.GetConfig();
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::WaveParams,
	    FLinearColor(static_cast<float>(MC.WavePeriodsSec[0]), static_cast<float>(MC.WavePeriodsSec[1]),
		             static_cast<float>(MC.WaveWeights[0]), static_cast<float>(MC.WaveWeights[1])));
	Mpc->SetVectorParameterValue(MurimSJMotionMpcParams::Speed0, FLinearColor(static_cast<float>(MC.SpeedCmSec[0]),
	                                                                          static_cast<float>(MC.SpeedCmSec[1]),
	                                                                          static_cast<float>(MC.SpeedCmSec[2]),
	                                                                          static_cast<float>(MC.SpeedCmSec[3])));
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::Speed1,
	    FLinearColor(static_cast<float>(MC.SpeedCmSec[4]), static_cast<float>(MC.SpeedCmSec[5]), 0.0f, 0.0f));
	Mpc->SetVectorParameterValue(MurimSJMotionMpcParams::Amp0, FLinearColor(static_cast<float>(MC.AmplitudeCm[0]),
	                                                                        static_cast<float>(MC.AmplitudeCm[1]),
	                                                                        static_cast<float>(MC.AmplitudeCm[2]),
	                                                                        static_cast<float>(MC.AmplitudeCm[3])));
	Mpc->SetVectorParameterValue(
	    MurimSJMotionMpcParams::Amp1,
	    FLinearColor(static_cast<float>(MC.AmplitudeCm[4]), static_cast<float>(MC.AmplitudeCm[5]), 0.0f, 0.0f));
	bHasPushedMotionConfigToMpc = true;
}

void UMurimTimeWeatherSubsystem::StepRegisteredBerths(bool bForceAll)
{
	if (CachedBerths.IsEmpty())
	{
		return;
	}
	const double PhaseSec = MotionModel.GetSnapshot().PhaseSec;
	FMurimViewPose View;
	const bool bHasView = ResolveViewPose(View);
	constexpr double TeleportDistSqCm = 2500.0 * 2500.0;
	const bool bTeleportSnap =
	    bHasView && (!bHasLastBerthCamLoc || FVector::DistSquared(View.LensCm, LastBerthCamLocCm) > TeleportDistSqCm);
	if (bHasView)
	{
		LastBerthCamLocCm = View.LensCm;
		bHasLastBerthCamLoc = true;
	}
	const FBerthStepQuery Query{View.LensCm, BerthStepCounter++, bHasView, bForceAll,
	                            bHasView && !bForceAll && !bTeleportSnap};

	bool bHasStale = false;
	for (int32 Idx = 0; Idx < CachedBerths.Num(); ++Idx)
	{
		AMurimBerthActor* Berth = CachedBerths[Idx].Get();
		if (!Berth)
		{
			bHasStale = true;
			continue;
		}
		double DistCm = 0.0;
		if (ResolveBerthStepDistance(*Berth, static_cast<uint32>(Idx), Query, DistCm))
		{
			Berth->ApplyMotionPose(MotionModel, PhaseSec, DistCm);
		}
	}
	if (bHasStale)
	{
		CachedBerths.RemoveAll([](const TWeakObjectPtr<AMurimBerthActor>& Ptr) { return !Ptr.IsValid(); });
	}
}

float UMurimTimeWeatherSubsystem::EvaluateCachedShelterSuppression(const FVector& WorldPointCm)
{
	if (bTitleScreenMode && !GIsAutomationTesting)
	{
		bCameraInsideBuilding = false;
		RoomLampLuxTarget = FLinearColor::Black;
		return 0.0f;
	}
	EnsureShelterDataReady();
	float MaxSuppression = 0.0f;
	if (ShelterGrid.IsPointSheltered(WorldPointCm.X, WorldPointCm.Y, WorldPointCm.Z))
	{
		MaxSuppression = 1.0f;
	}
	bool bHasStale = false;
	bCameraInsideBuilding = false;
	RoomLampLuxTarget = FLinearColor::Black;
	for (FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
	{
		const AMurimInteriorShelterVolume* Volume = Entry.Volume.Get();
		if (!Volume)
		{
			bHasStale = true;
			continue;
		}
		if (!Entry.WorldBounds.IsInsideOrOn(WorldPointCm) || !Volume->ContainsWorldPoint(WorldPointCm))
		{
			continue;
		}
		MaxSuppression = FMath::Max(MaxSuppression, Volume->GetFogSuppressionAlpha());
		// An open shed keeps the rain off. The eye still sees the street and the sky lights the floor.
		if (OpenAirBuildingIds.Contains(Volume->GetBuildingId()))
		{
			continue;
		}
		bCameraInsideBuilding = true;
		if (AtmosphereProfile.bActive)
		{
			RoomLampLuxTarget = ComputeRoomLampLux(Entry, WorldPointCm);
		}
	}
	if (bHasStale)
	{
		CachedShelterVolumes.RemoveAll([](const FCachedShelterVolumeEntry& Entry)
		                               { return !Entry.Volume.IsValid(); });
		CachedShelterVolumeKeys.Reset();
		for (const FCachedShelterVolumeEntry& Entry : CachedShelterVolumes)
		{
			if (const AMurimInteriorShelterVolume* Volume = Entry.Volume.Get())
			{
				CachedShelterVolumeKeys.Add(FObjectKey(Volume));
			}
		}
		bRoomLampIndexDirty = true;
	}
	return MaxSuppression;
}

void UMurimTimeWeatherSubsystem::UpdateCameraShelterAndDistrict()
{
	FMurimViewPose View;
	if (!ResolveViewPose(View))
	{
		return;
	}

	ActiveDistrict = DistrictModel.ResolveDistrict(View.BodyCm.X, View.BodyCm.Y);
	const FVector& CamWorldLoc = View.LensCm;
	if (bHasCheckedCameraShelter && CamWorldLoc.Equals(LastCheckedCameraPosCm, 1.0))
	{
		return;
	}
	bHasCheckedCameraShelter = true;
	LastCheckedCameraPosCm = CamWorldLoc;

	const float PrevShelterAlpha = LastCameraShelterAlpha;
	LastCameraShelterAlpha = EvaluateCachedShelterSuppression(CamWorldLoc);
	// The city's pockets sit on open water, so a camera under a roof must not thin the far canal.
	if (!AtmosphereProfile.bActive && !FMath::IsNearlyEqual(PrevShelterAlpha, LastCameraShelterAlpha, 0.05f))
	{
		const float ShelterFogScale = FMath::Lerp(1.0f, 0.25f, LastCameraShelterAlpha);
		DriveLocalFogVolumes(ShelterFogScale, true);
	}
}

void UMurimTimeWeatherSubsystem::UpdateFrustumTrackedVfxLocations()
{
	FMurimViewPose Pose;
	if (!ResolveViewPose(Pose))
	{
		return;
	}
	const FVector& CamLoc = Pose.LensCm;
	if (bHasVfxTrackPose && CamLoc.Equals(LastVfxTrackCamLoc, 25.0) &&
	    FMath::IsNearlyEqual(Pose.YawDeg, LastVfxTrackYawDeg, 2.0))
	{
		return;
	}
	bHasVfxTrackPose = true;
	LastVfxTrackCamLoc = CamLoc;
	LastVfxTrackYawDeg = Pose.YawDeg;
	const FVector ForwardXY =
	    FRotator(0.0, Pose.YawDeg, 0.0).Vector().GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector AheadXY(CamLoc.X + ForwardXY.X * 1400.0, CamLoc.Y + ForwardXY.Y * 1400.0, CamLoc.Z);

	auto TrackSlotIfActive = [this, &AheadXY, &CamLoc](EVfxSlot Slot, double ZOffsetCm)
	{
		const int32 SlotIdx = static_cast<int32>(Slot);
		if (GetVfxSpawnRateForSlot(SlotIdx, CachedMpcSnapshot) > 0.001f)
		{
			UpdateVfxLocation(CachedVfxComps[SlotIdx].Get(), FVector(AheadXY.X, AheadXY.Y, CamLoc.Z + ZOffsetCm));
		}
	};
	TrackSlotIfActive(EVfxSlot::Rain, 1800.0);
	TrackSlotIfActive(EVfxSlot::Snow, 1200.0);
	TrackSlotIfActive(EVfxSlot::AutumnLeaves, 900.0);
	TrackSlotIfActive(EVfxSlot::WindGust, 200.0);
}
