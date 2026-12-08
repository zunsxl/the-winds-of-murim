#include "Core/MurimTimeWeatherSubsystem.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"

namespace
{
	FLinearColor ToLinearColor(const FMurimVec3& V)
	{
		return FLinearColor(static_cast<float>(V.X), static_cast<float>(V.Y), static_cast<float>(V.Z), 0.0f);
	}

	void ApplyDirectionalLightFromVector(ADirectionalLight* Light, const FMurimVec3& SourceDir, float BaseIntensity)
	{
		if (!Light)
		{
			return;
		}
		// Light travels from sky toward origin (-SourceDir).
		const FVector TravelDir(-SourceDir.X, -SourceDir.Y, -SourceDir.Z);
		if (!TravelDir.IsNearlyZero())
		{
			Light->SetActorRotation(TravelDir.Rotation());
		}
		if (ULightComponent* LightComp = Light->GetLightComponent())
		{
			const float Elevation = static_cast<float>(FMath::Max(0.0, SourceDir.Z));
			LightComp->SetIntensity(BaseIntensity * FMath::Clamp(Elevation * 1.25f, 0.0f, 1.0f));
		}
	}
}

bool UMurimTimeWeatherSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World != nullptr && World->IsGameWorld();
}

void UMurimTimeWeatherSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	UMurimConfigFileLoader::LoadClockConfig(ClockConfig);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherConfig);
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;

	ClockModel.Configure(ClockConfig);
	WeatherModel.Configure(WeatherConfig, ActiveWorldSeed);

	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(MurimAssetPaths::MpcWorldState));
	if (FPackageName::DoesPackageExist(PackageName))
	{
		CachedMpcAsset = LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcWorldState);
	}

	FocusDeactivatedHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
		this,
		&UMurimTimeWeatherSubsystem::HandleApplicationDeactivated);

	EnterTitleScreen();
}

void UMurimTimeWeatherSubsystem::Deinitialize()
{
	FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(FocusDeactivatedHandle);
	FocusDeactivatedHandle.Reset();

	CachedMpcInstance = nullptr;
	CachedMpcAsset = nullptr;
	CachedSunLight.Reset();
	CachedMoonLight.Reset();
	CachedHeightFog.Reset();
	CachedValleyMistVfx.Reset();
	CachedRainVfx.Reset();
	CachedSnowVfx.Reset();
	CachedAutumnLeavesVfx.Reset();

	Super::Deinitialize();
}

void UMurimTimeWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ResolveWorldBindings();
	RefreshSnapshotsAndOutputs();
}

void UMurimTimeWeatherSubsystem::ResolveWorldBindings()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (CachedMpcAsset)
	{
		CachedMpcInstance = World->GetParameterCollectionInstance(CachedMpcAsset);
	}

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		AActor* Actor = *It;
		if (!Actor)
		{
			continue;
		}
		if (Actor->ActorHasTag(MurimSceneTags::SunLight))
		{
			CachedSunLight = Cast<ADirectionalLight>(Actor);
		}
		else if (Actor->ActorHasTag(MurimSceneTags::MoonLight))
		{
			CachedMoonLight = Cast<ADirectionalLight>(Actor);
		}
		else if (Actor->ActorHasTag(MurimSceneTags::HeightFog))
		{
			CachedHeightFog = Cast<AExponentialHeightFog>(Actor);
		}
		else if (Actor->ActorHasTag(MurimSceneTags::ValleyMistVfx))
		{
			CachedValleyMistVfx = Actor->FindComponentByClass<UNiagaraComponent>();
		}
		else if (Actor->ActorHasTag(MurimSceneTags::RainVfx))
		{
			CachedRainVfx = Actor->FindComponentByClass<UNiagaraComponent>();
		}
		else if (Actor->ActorHasTag(MurimSceneTags::SnowVfx))
		{
			CachedSnowVfx = Actor->FindComponentByClass<UNiagaraComponent>();
		}
		else if (Actor->ActorHasTag(MurimSceneTags::AutumnLeavesVfx))
		{
			CachedAutumnLeavesVfx = Actor->FindComponentByClass<UNiagaraComponent>();
		}
	}
}

void UMurimTimeWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bTitleScreenMode)
	{
		return;
	}

	const uint64 TicksAdvanced = ClockModel.Step(static_cast<double>(DeltaTime));
	WeatherModel.Update(ClockModel, TicksAdvanced);
	RefreshSnapshotsAndOutputs();

	if (TicksAdvanced > 0)
	{
		TimeWeatherChangedDelegate.Broadcast();
	}
}

TStatId UMurimTimeWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimTimeWeatherSubsystem, STATGROUP_Tickables);
}

void UMurimTimeWeatherSubsystem::EnterTitleScreen()
{
	bTitleScreenMode = true;
	bMenuOpen = false;
	bPausedBeforeMenu = false;
	ClockModel.ConfigureForTitleScreen();
	WeatherModel.ConfigureForTitleScreen(ClockModel);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::StartNewSession(uint64 WorldSeedOverride)
{
	bTitleScreenMode = false;
	bMenuOpen = false;
	bPausedBeforeMenu = false;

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
	WeatherModel.ResetToSessionStart(ActiveWorldSeed);
	RefreshSnapshotsAndOutputs();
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
	RefreshSnapshotsAndOutputs();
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
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetSpeed(EMurimClockSpeed NewSpeed)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetSpeed(NewSpeed);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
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
	RefreshSnapshotsAndOutputs();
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
		RefreshSnapshotsAndOutputs();
		TimeWeatherChangedDelegate.Broadcast();
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationFocusLost()
{
	if (bTitleScreenMode)
	{
		return;
	}
	bPausedBeforeMenu = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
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
	const bool bWasPaused = ClockModel.IsPaused();
	if (bWasPaused || TicksToAdvance == 0)
	{
		return;
	}
	const double StepSec = ClockConfig.BaseTickSeconds / static_cast<double>(FMath::Max(1, ClockModel.GetSpeedMultiplier()));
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
	const EMurimClockSpeed KeepSpeed = ClockModel.GetLastActiveSpeed();
	ClockModel.Configure(OverrideCfg);
	ClockModel.SetSpeed(KeepSpeed);
	ClockModel.SetPaused(bKeepPaused);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceWeather(EMurimWeatherState TargetState, bool bImmediate)
{
	if (bImmediate)
	{
		WeatherModel.ForceWeatherImmediate(TargetState);
	}
	else
	{
		WeatherModel.ForceWeatherTransition(TargetState);
	}
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}
#endif

void UMurimTimeWeatherSubsystem::RefreshSnapshotsAndOutputs()
{
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	UpdateLightingAndVfx();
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

	CachedMpcSnapshot.WindDirection = FLinearColor(static_cast<float>(S.WindDirection.X), static_cast<float>(S.WindDirection.Y), 0.0f, 0.0f);
	CachedMpcSnapshot.SunDirection = ToLinearColor(S.SunDirection);
	CachedMpcSnapshot.MoonDirection = ToLinearColor(S.MoonDirection);
	CachedMpcSnapshot.SeasonalFoliageTint = FLinearColor(
		S.SeasonalFoliageTint.R,
		S.SeasonalFoliageTint.G,
		S.SeasonalFoliageTint.B,
		S.SeasonalFoliageTint.A);
}

void UMurimTimeWeatherSubsystem::PushSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedMpcInstance;
	if (!Mpc)
	{
		return;
	}

	Mpc->SetScalarParameterValue(MurimMpcParams::TimeOfDay01, CachedMpcSnapshot.TimeOfDay01);
	Mpc->SetScalarParameterValue(MurimMpcParams::SeasonIndex, CachedMpcSnapshot.SeasonIndex);
	Mpc->SetScalarParameterValue(MurimMpcParams::SeasonProgress, CachedMpcSnapshot.SeasonProgress);
	Mpc->SetScalarParameterValue(MurimMpcParams::Wetness, CachedMpcSnapshot.Wetness);
	Mpc->SetScalarParameterValue(MurimMpcParams::SnowCover, CachedMpcSnapshot.SnowCover);
	Mpc->SetScalarParameterValue(MurimMpcParams::FrostLevel, CachedMpcSnapshot.FrostLevel);
	Mpc->SetScalarParameterValue(MurimMpcParams::MistDensity, CachedMpcSnapshot.MistDensity);
	Mpc->SetScalarParameterValue(MurimMpcParams::CloudCoverage, CachedMpcSnapshot.CloudCoverage);
	Mpc->SetScalarParameterValue(MurimMpcParams::WindStrength, CachedMpcSnapshot.WindStrength);
	Mpc->SetScalarParameterValue(MurimMpcParams::WindTime, CachedMpcSnapshot.WindTime);
	Mpc->SetScalarParameterValue(MurimMpcParams::DeciduousBareness, CachedMpcSnapshot.DeciduousBareness);
	Mpc->SetScalarParameterValue(MurimMpcParams::SpringBlossomWeight, CachedMpcSnapshot.SpringBlossomWeight);
	Mpc->SetScalarParameterValue(MurimMpcParams::RainIntensity, CachedMpcSnapshot.RainIntensity);
	Mpc->SetScalarParameterValue(MurimMpcParams::SnowIntensity, CachedMpcSnapshot.SnowIntensity);
	Mpc->SetScalarParameterValue(MurimMpcParams::AutumnLeafFallActive, CachedMpcSnapshot.AutumnLeafFallActive);
	Mpc->SetScalarParameterValue(MurimMpcParams::SimulationPaused, CachedMpcSnapshot.SimulationPaused);

	Mpc->SetVectorParameterValue(MurimMpcParams::WindDirection, CachedMpcSnapshot.WindDirection);
	Mpc->SetVectorParameterValue(MurimMpcParams::SunDirection, CachedMpcSnapshot.SunDirection);
	Mpc->SetVectorParameterValue(MurimMpcParams::MoonDirection, CachedMpcSnapshot.MoonDirection);
	Mpc->SetVectorParameterValue(MurimMpcParams::SeasonalFoliageTint, CachedMpcSnapshot.SeasonalFoliageTint);
}

void UMurimTimeWeatherSubsystem::UpdateLightingAndVfx()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	ApplyDirectionalLightFromVector(CachedSunLight.Get(), S.SunDirection, 8.5f);
	ApplyDirectionalLightFromVector(CachedMoonLight.Get(), S.MoonDirection, 0.85f);

	if (AExponentialHeightFog* FogActor = CachedHeightFog.Get())
	{
		if (UExponentialHeightFogComponent* FogComp = FogActor->GetComponent())
		{
			FogComp->SetFogDensity(0.008f + 0.032f * CachedMpcSnapshot.MistDensity);
		}
	}

	const float SimSpeed = S.bSimulationPaused
		? 0.0f
		: static_cast<float>(FMath::Min(static_cast<double>(ClockModel.GetSpeedMultiplier()), MurimConfigLimits::MaxVfxVisualSpeed));
	const FVector WindVec(
		S.WindDirection.X * S.WindStrength,
		S.WindDirection.Y * S.WindStrength,
		0.0);

	UpdateNiagaraSystem(CachedValleyMistVfx.Get(), CachedMpcSnapshot.MistDensity, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedRainVfx.Get(), CachedMpcSnapshot.RainIntensity, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedSnowVfx.Get(), CachedMpcSnapshot.SnowIntensity, SimSpeed, WindVec);
	UpdateNiagaraSystem(CachedAutumnLeavesVfx.Get(), CachedMpcSnapshot.AutumnLeafFallActive, SimSpeed, WindVec);
}

void UMurimTimeWeatherSubsystem::UpdateNiagaraSystem(
	UNiagaraComponent* Comp,
	float SpawnRateScale,
	float SimSpeed,
	const FVector& WindVec) const
{
	if (!Comp)
	{
		return;
	}
	Comp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, SpawnRateScale);
	Comp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, SimSpeed);
	Comp->SetVariableVec3(MurimNiagaraParams::WindVector, WindVec);
	Comp->SetPaused(SimSpeed <= 0.0f);
}

void UMurimTimeWeatherSubsystem::HandleApplicationDeactivated()
{
	HandleApplicationFocusLost();
}
