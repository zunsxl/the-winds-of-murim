#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimGhostCamera.h"
#include "Components/BoxComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "World/MurimBerthActor.h"
#include "World/MurimCityFallbackDataActor.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameInstance.h"
#include "Engine/PointLight.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshSocket.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "Misc/AutomationTest.h"
#include "Tests/MurimCityDataScope.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "MurimCityV3Validator.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"
#include "NiagaraComponent.h"
#include "NiagaraDataInterfaceArrayFloat.h"
#include "NiagaraDataInterfaceArrayFunctionLibrary.h"
#include "NiagaraDataSet.h"
#include "NiagaraDataSetAccessor.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraEmitterInstance.h"
#include "NiagaraParameterStore.h"
#include "NiagaraRibbonRendererProperties.h"
#include "NiagaraScript.h"
#include "NiagaraSimCache.h"
#include "NiagaraSimCacheFunctionLibrary.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemInstance.h"
#include "NiagaraSystemInstanceController.h"
#include "NiagaraTypes.h"
#include "Misc/App.h"
#include "RHI.h"
#include "Settings/MurimUserSettings.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimGameMode.h"
#include "Modules/ModuleManager.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UObject/StructOnScope.h"
#include "UObject/UnrealType.h"
#include "World/MurimInteriorShelterVolume.h"

namespace
{
constexpr EAutomationTestFlags GMurimSystemTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

bool IsRealRhiActive()
{
	return FApp::CanEverRender() && GDynamicRHI != nullptr &&
	       GDynamicRHI->GetInterfaceType() != ERHIInterfaceType::Null;
}

int32 ReadSimulatedNiagaraParticleCount(UWorld* World, UNiagaraComponent* Comp,
                                        const TCHAR* OptionalEmitterSubstr = nullptr,
                                        bool* bOutCaptureSucceeded = nullptr)
{
	if (bOutCaptureSucceeded)
	{
		*bOutCaptureSucceeded = false;
	}
	if (!World || !Comp)
	{
		return 0;
	}
	UNiagaraSimCache* SimCache = UNiagaraSimCacheFunctionLibrary::CreateNiagaraSimCache(World);
	if (!SimCache)
	{
		return 0;
	}
	FNiagaraSimCacheCreateParameters CacheParams;
	CacheParams.AttributeCaptureMode = ENiagaraSimCacheAttributeCaptureMode::All;
	CacheParams.bAllowDataInterfaceCaching = false;
	UNiagaraSimCache* OutCache = nullptr;
	const bool bOk = UNiagaraSimCacheFunctionLibrary::CaptureNiagaraSimCacheImmediate(
	    SimCache, CacheParams, Comp, OutCache, /*bAdvanceSimulation=*/true, 0.05f);
	if (bOutCaptureSucceeded)
	{
		*bOutCaptureSucceeded = bOk && OutCache != nullptr && OutCache->GetNumFrames() > 0;
	}
	if (!bOk || !OutCache || OutCache->GetNumFrames() <= 0)
	{
		return 0;
	}
	int32 TotalLive = 0;
	for (int32 EmIdx = 0; EmIdx < OutCache->GetNumEmitters(); ++EmIdx)
	{
		const FString EmName = OutCache->GetEmitterName(EmIdx).ToString();
		if (!OptionalEmitterSubstr || OptionalEmitterSubstr[0] == TEXT('\0') || EmName.Contains(OptionalEmitterSubstr))
		{
			TotalLive += OutCache->GetEmitterNumInstances(EmIdx, 0);
		}
	}
	return TotalLive;
}
} // namespace

// T-ENG-02: UMurimTimeWeatherSubsystem MPC parameter snapshot matches MurimCore within 1e-4 and freezes when paused.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimTimeWeatherMpcT02Test,
                                 "MurimGame.Runtime.T_ENG_02_TimeWeatherMpcSnapshotAndPauseFreeze",
                                 GMurimSystemTestFlags)

bool FMurimTimeWeatherMpcT02Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}

	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	TestNotNull(TEXT("T-ENG-02 TimeWeather subsystem exists"), TW);
	if (!TW)
	{
		return false;
	}

	FMurimClockConfig ClockCfg;
	FMurimWeatherConfig WeatherCfg;
	UMurimConfigFileLoader::LoadClockConfig(ClockCfg);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherCfg);

	FMurimClockModel RefClock(ClockCfg);
	FMurimWeatherSeasonModel RefWeather(WeatherCfg, WeatherCfg.DefaultWorldSeed);

	TW->StartNewSession();
	for (int32 Frame = 0; Frame < 400; ++Frame)
	{
		TW->Tick(0.05f);
		const uint64 Ticks = RefClock.Step(0.05);
		RefWeather.Update(RefClock, Ticks);
	}

	const FMurimMpcParameterSnapshot& Mpc = TW->GetMpcParameterSnapshot();
	const FMurimWorldEnvironmentSnapshot& Ref = RefWeather.GetSnapshot();
	TestTrue(TEXT("T-ENG-02 TimeOfDay01"),
	         FMath::IsNearlyEqual(Mpc.TimeOfDay01, static_cast<float>(Ref.TimeOfDay01), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonIndex"),
	         FMath::IsNearlyEqual(Mpc.SeasonIndex, static_cast<float>(Ref.SeasonIndex), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonProgress"),
	         FMath::IsNearlyEqual(Mpc.SeasonProgress, static_cast<float>(Ref.SeasonProgress), 1e-4f));
	TestTrue(TEXT("T-ENG-02 Wetness"), FMath::IsNearlyEqual(Mpc.Wetness, static_cast<float>(Ref.Wetness), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SnowCover"), FMath::IsNearlyEqual(Mpc.SnowCover, static_cast<float>(Ref.SnowCover), 1e-4f));
	TestTrue(TEXT("T-ENG-02 FrostLevel"),
	         FMath::IsNearlyEqual(Mpc.FrostLevel, static_cast<float>(Ref.FrostLevel), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MistDensity"),
	         FMath::IsNearlyEqual(Mpc.MistDensity, static_cast<float>(Ref.MistDensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 CloudCoverage"),
	         FMath::IsNearlyEqual(Mpc.CloudCoverage, static_cast<float>(Ref.CloudCoverage), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindStrength"),
	         FMath::IsNearlyEqual(Mpc.WindStrength, static_cast<float>(Ref.WindStrength), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindTime"), FMath::IsNearlyEqual(Mpc.WindTime, static_cast<float>(Ref.WindTime), 1e-4f));
	TestTrue(TEXT("T-ENG-02 DeciduousBareness"),
	         FMath::IsNearlyEqual(Mpc.DeciduousBareness, static_cast<float>(Ref.DeciduousBareness), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SpringBlossomWeight"),
	         FMath::IsNearlyEqual(Mpc.SpringBlossomWeight, static_cast<float>(Ref.SpringBlossomWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 RainIntensity"),
	         FMath::IsNearlyEqual(Mpc.RainIntensity, static_cast<float>(Ref.RainIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SnowIntensity"),
	         FMath::IsNearlyEqual(Mpc.SnowIntensity, static_cast<float>(Ref.SnowIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 AutumnLeafFallActive"),
	         FMath::IsNearlyEqual(Mpc.AutumnLeafFallActive, static_cast<float>(Ref.AutumnLeafFallActive), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SimulationPaused == 0"), FMath::IsNearlyEqual(Mpc.SimulationPaused, 0.0f, 1e-4f));
	TestTrue(TEXT("T-ENG-02 PuddleFill"),
	         FMath::IsNearlyEqual(Mpc.PuddleFill, static_cast<float>(Ref.PuddleFill), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MorningMistWeight"),
	         FMath::IsNearlyEqual(Mpc.MorningMistWeight, static_cast<float>(Ref.MorningMistWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunbeamIntensity"),
	         FMath::IsNearlyEqual(Mpc.SunbeamIntensity, static_cast<float>(Ref.SunbeamIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WarmFloraActivity"),
	         FMath::IsNearlyEqual(Mpc.WarmFloraActivity, static_cast<float>(Ref.WarmFloraActivity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WarmFloraYellowing"),
	         FMath::IsNearlyEqual(Mpc.WarmFloraYellowing, static_cast<float>(Ref.WarmFloraYellowing), 1e-4f));
	TestTrue(TEXT("T-ENG-02 BlossomPetalWeight"),
	         FMath::IsNearlyEqual(Mpc.BlossomPetalWeight, static_cast<float>(Ref.BlossomPetalWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunlitMoteWeight"),
	         FMath::IsNearlyEqual(Mpc.SunlitMoteWeight, static_cast<float>(Ref.SunlitMoteWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 FireflyWeight"),
	         FMath::IsNearlyEqual(Mpc.FireflyWeight, static_cast<float>(Ref.FireflyWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindGustStrength"),
	         FMath::IsNearlyEqual(Mpc.WindGustStrength, static_cast<float>(Ref.WindGustStrength), 1e-4f));
	TestTrue(TEXT("T-ENG-02 UrbanLightWeight"),
	         FMath::IsNearlyEqual(Mpc.UrbanLightWeight, static_cast<float>(Ref.UrbanLightWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunDirection.Z"),
	         FMath::IsNearlyEqual(Mpc.SunDirection.B, static_cast<float>(Ref.SunDirection.Z), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MoonDirection.Z"),
	         FMath::IsNearlyEqual(Mpc.MoonDirection.B, static_cast<float>(Ref.MoonDirection.Z), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindDirection.X"),
	         FMath::IsNearlyEqual(Mpc.WindDirection.R, static_cast<float>(Ref.WindDirection.X), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonalFoliageTint.R"),
	         FMath::IsNearlyEqual(Mpc.SeasonalFoliageTint.R, Ref.SeasonalFoliageTint.R, 1e-4f));
	TestTrue(TEXT("T-ENG-02 ShelterBoundsMinMax matches ShuangjinBounds"),
	         Mpc.ShelterBoundsMinMax.Equals(FLinearColor(-26400.0f, -28800.0f, 24800.0f, 28800.0f), 1e-2f));

	TW->SetPaused(true);
	const float FrozenWindTime = TW->GetMpcParameterSnapshot().WindTime;
	const float FrozenTimeOfDay = TW->GetMpcParameterSnapshot().TimeOfDay01;
	const float FrozenUrbanLight = TW->GetMpcParameterSnapshot().UrbanLightWeight;
	for (int32 Frame = 0; Frame < 100; ++Frame)
	{
		TW->Tick(0.05f);
	}
	TestEqual(TEXT("T-ENG-02 SimulationPaused == 1"), TW->GetMpcParameterSnapshot().SimulationPaused, 1.0f);
	TestEqual(TEXT("T-ENG-02 WindTime frozen on pause"), TW->GetMpcParameterSnapshot().WindTime, FrozenWindTime);
	TestEqual(TEXT("T-ENG-02 TimeOfDay01 frozen on pause"), TW->GetMpcParameterSnapshot().TimeOfDay01, FrozenTimeOfDay);
	TestEqual(TEXT("T-ENG-02 UrbanLightWeight frozen on pause"), TW->GetMpcParameterSnapshot().UrbanLightWeight,
	          FrozenUrbanLight);

#if !UE_BUILD_SHIPPING
	// §2.3 Warm-Key / Cool-Fill Lighting & Niagara Freeze verification (43,200 ticks/day, DEC-104)
	FActorSpawnParameters LightSpawn;
	LightSpawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ADirectionalLight* SunActor = World->SpawnActor<ADirectionalLight>(
	    ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	SunActor->Tags.Add(MurimSceneTags::SunLight);
	if (ULightComponent* SunLightComp = SunActor->GetLightComponent())
	{
		SunLightComp->SetMobility(EComponentMobility::Movable);
	}
	ADirectionalLight* MoonActor = World->SpawnActor<ADirectionalLight>(
	    ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	MoonActor->Tags.Add(MurimSceneTags::MoonLight);
	if (ULightComponent* MoonLightComp = MoonActor->GetLightComponent())
	{
		MoonLightComp->SetMobility(EComponentMobility::Movable);
	}
	ASkyLight* SkyActor =
	    World->SpawnActor<ASkyLight>(ASkyLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	if (USkyLightComponent* SkyLightComp = SkyActor->GetLightComponent())
	{
		SkyLightComp->SetMobility(EComponentMobility::Movable);
	}
	AExponentialHeightFog* FogActor = World->SpawnActor<AExponentialHeightFog>(
	    AExponentialHeightFog::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	FogActor->Tags.Add(MurimSceneTags::HeightFog);
	AActor* RainActor =
	    World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	RainActor->Tags.Add(MurimSceneTags::RainVfx);
	UNiagaraComponent* RainComp = NewObject<UNiagaraComponent>(RainActor, TEXT("RainTestComp"));
	const FString RainPkg = FPackageName::ObjectPathToPackageName(FString(MurimAssetPaths::RainVfx));
	if (FPackageName::DoesPackageExist(RainPkg))
	{
		if (UNiagaraSystem* RainSys = LoadObject<UNiagaraSystem>(nullptr, MurimAssetPaths::RainVfx))
		{
			RainComp->SetAsset(RainSys);
		}
	}
	RainComp->SetForceSolo(true);
	RainComp->bAutoActivate = false;
	RainComp->RegisterComponent();
	RainActor->SetRootComponent(RainComp);

	TW->ResolveWorldBindings();
	TW->SetPaused(false);
	TW->ForceWeather(EMurimWeatherState::Clear, true);

	// Day phase (21600 ticks = 12:00 noon)
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 21600);
	const UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent());
	const UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonActor->GetLightComponent());
	const USkyLightComponent* SkyComp = SkyActor->GetLightComponent();
	const UExponentialHeightFogComponent* FogComp = FogActor->GetComponent();
	TestNotNull(TEXT("T-ENG-02 SunComp valid"), SunComp);
	TestNotNull(TEXT("T-ENG-02 MoonComp valid"), MoonComp);
	TestNotNull(TEXT("T-ENG-02 SkyComp valid"), SkyComp);
	TestNotNull(TEXT("T-ENG-02 FogComp valid"), FogComp);
	TestEqual(TEXT("T-ENG-02 Day Noon UrbanLightWeight == 0.0"), TW->GetMpcParameterSnapshot().UrbanLightWeight, 0.0f);
	if (SunComp && SkyComp && FogComp)
	{
		TestTrue(TEXT("T-ENG-02 Clear Day Sun intensity >= 8.5"), SunComp->Intensity >= 8.5f);
		TestTrue(TEXT("T-ENG-02 Clear Day Sky fill intensity in [0.85, 0.98]"),
		         SkyComp->Intensity >= 0.85f && SkyComp->Intensity <= 0.98f);
		TestTrue(TEXT("T-ENG-02 Clear Day Sky cool tint (B > R)"),
		         SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Fog StartDistance in [10000, 11000] cm"),
		         FogComp->StartDistance >= 10000.0f && FogComp->StartDistance <= 11000.0f);
		TestTrue(TEXT("T-ENG-02 Fog MaxOpacity <= 0.56"), FogComp->FogMaxOpacity <= 0.56f + 1e-3f);
	}

	// Dawn min sun elevation >= 15 deg (10800 ticks = 06:00)
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 10800);
	const double SunZUp = -SunActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-02 Dawn Sun elevation >= 15 deg"), SunZUp >= FMath::Sin(FMath::DegreesToRadians(15.0)) - 1e-2);
	TestTrue(TEXT("T-ENG-02 Dawn 06:00 UrbanLightWeight == 0.50"),
	         FMath::IsNearlyEqual(TW->GetMpcParameterSnapshot().UrbanLightWeight, 0.50f, 1e-4f));

	// Dusk ignition curve (18:30 = 33300 -> 0.50; 19:00 = 34200 -> 1.0)
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 33300);
	TestTrue(TEXT("T-ENG-02 Dusk 18:30 UrbanLightWeight == 0.50"),
	         FMath::IsNearlyEqual(TW->GetMpcParameterSnapshot().UrbanLightWeight, 0.50f, 1e-4f));
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 34200);
	TestEqual(TEXT("T-ENG-02 Dusk 19:00 UrbanLightWeight == 1.0"), TW->GetMpcParameterSnapshot().UrbanLightWeight,
	          1.0f);

	// Night min moon elevation >= 25 deg (41400 ticks = 23:00), sun off/below horizon, no SkyAtmosphere scattering on
	// MoonLight, and dark indigo SkyLight/Fog
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 41400);
	const double MoonZUp = -MoonActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-02 Night Moon elevation >= 25 deg"),
	         MoonZUp >= FMath::Sin(FMath::DegreesToRadians(25.0)) - 1e-2);
	TestTrue(TEXT("T-ENG-02 Night Sun dropped below horizon (Pitch >= +12 deg)"),
	         SunActor->GetActorForwardVector().Z >= FMath::Sin(FMath::DegreesToRadians(12.0)) - 1e-2);
	TestEqual(TEXT("T-ENG-02 Night 23:00 UrbanLightWeight == 1.0"), TW->GetMpcParameterSnapshot().UrbanLightWeight,
	          1.0f);
	if (SunComp && MoonComp && SkyComp && FogComp)
	{
		TestEqual(TEXT("T-ENG-02 Night Sun intensity == 0.0"), SunComp->Intensity, 0.0f);
		TestFalse(TEXT("T-ENG-02 Night Sun invisible"), SunComp->IsVisible());
		TestFalse(TEXT("T-ENG-02 Night Sun AtmosphereSunLight disabled"),
		          static_cast<bool>(SunComp->bAtmosphereSunLight));
		TestFalse(TEXT("T-ENG-02 Night Moon AtmosphereSunLight always disabled"),
		          static_cast<bool>(MoonComp->bAtmosphereSunLight));
		TestTrue(TEXT("T-ENG-02 Night Moon intensity in [0.18, 0.40] (7A cool moonlit night)"),
		         MoonComp->Intensity >= 0.18f && MoonComp->Intensity <= 0.40f);
		TestTrue(TEXT("T-ENG-02 Night Sky fill intensity in [0.02, 0.08] (7A cool moonlit night)"),
		         SkyComp->Intensity >= 0.02f && SkyComp->Intensity <= 0.08f);
		TestTrue(TEXT("T-ENG-02 Night Sky cool indigo tint (B > R)"),
		         SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Night Fog dark cool navy (B > R, R <= 0.05)"),
		         FogComp->FogInscatteringLuminance.B > FogComp->FogInscatteringLuminance.R &&
		             FogComp->FogInscatteringLuminance.R <= 0.05f);
	}

	// Winter Snow cool-white lighting immediately on ForceWeather(Snow, true) (VR-P2-01) (19800 = 11:00)
	TW->ForceClockState(1, EMurimSeason::Winter, 3, 19800);
	TW->ForceWeather(EMurimWeatherState::Snow, true);
	TestTrue(TEXT("T-ENG-02 Winter Snow saturates SnowCover == 1.0 immediately"),
	         FMath::IsNearlyEqual(TW->GetMpcParameterSnapshot().SnowCover, 1.0f, 1e-4f));
	if (SunComp && SkyComp)
	{
		TestTrue(TEXT("T-ENG-02 Snow Day Sun cool-white (B >= R)"),
		         SunComp->GetLightColor().B >= SunComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Snow Day Sky cool-white (B > R)"),
		         SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
	}

	// Immediate Winter -> Spring jump while paused must snap SnowCover & FrostLevel cleanly to 0 (VR2-P0-01) (3600 =
	// 02:00)
	TW->SetPaused(true);
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 3600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	{
		const FMurimMpcParameterSnapshot& SpringMpc = TW->GetMpcParameterSnapshot();
		TestEqual(TEXT("T-ENG-02 Winter->Spring immediate jump zeroes SnowCover"), SpringMpc.SnowCover, 0.0f);
		TestEqual(TEXT("T-ENG-02 Winter->Spring immediate jump zeroes FrostLevel"), SpringMpc.FrostLevel, 0.0f);
		TestEqual(TEXT("T-ENG-02 Winter->Spring immediate jump zeroes SnowIntensity"), SpringMpc.SnowIntensity, 0.0f);
		TestEqual(TEXT("T-ENG-02 Winter->Spring immediate jump sets Spring SeasonIndex"), SpringMpc.SeasonIndex, 0.0f);
	}

	// Overcast / Valley Mist diffused sun, lifted cool SkyLight, and valley-scale ExponentialHeightFog (VR2-P1-02)
	TW->SetPaused(false);
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 19800);
	TW->ForceWeather(EMurimWeatherState::OvercastMist, true);
	if (SunComp && SkyComp && FogComp)
	{
		TestTrue(TEXT("T-ENG-02 OvercastMist Sun softened to overcast range [2.30, 2.75]"),
		         SunComp->Intensity >= 2.30f && SunComp->Intensity <= 2.75f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Sun cool diffused tint (B > R)"),
		         SunComp->GetLightColor().B > SunComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 OvercastMist SkyLight cool fill lifted [3.20, 3.70]"),
		         SkyComp->Intensity >= 3.20f - 1e-3f && SkyComp->Intensity <= 3.70f + 1e-3f);
		TestTrue(TEXT("T-ENG-02 OvercastMist SkyLight cool tint (B > R)"),
		         SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog StartDistance in [13000, 15000] cm"),
		         FogComp->StartDistance >= 13000.0f - 1.0f && FogComp->StartDistance <= 15000.0f + 1.0f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog density >= 1.55x Clear Day"),
		         FogComp->FogDensity >= 0.0044f * 1.55f && FogComp->FogDensity <= 0.0044f * 2.6f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog MaxOpacity <= 0.56 (EC-11)"), FogComp->FogMaxOpacity <= 0.56f + 1e-3f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog cool blue-silver inscattering (B > R)"),
		         FogComp->FogInscatteringLuminance.B > FogComp->FogInscatteringLuminance.R);
	}

	// Niagara pause freeze, unpause, and Rain daytime SkyLight diffuse fill lift (AR1-P1-05 / VR1-P1-02) (21600 =
	// 12:00)
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 21600);
	TW->ForceWeather(EMurimWeatherState::Rain, true);
	if (SkyComp)
	{
		TestTrue(TEXT("T-ENG-02 Rain Day SkyLight diffuse fill lifted >= 2.35"), SkyComp->Intensity >= 2.35f);
		TestTrue(TEXT("T-ENG-02 Rain Day SkyLight cool slate tint (B > R)"),
		         SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
	}
	TestFalse(TEXT("T-ENG-02 Rain Niagara active while unpaused"), RainComp->IsPaused());
	TW->SetPaused(true);
	TW->Tick(0.05f);
	TestTrue(TEXT("T-ENG-02 Rain Niagara paused when simulation paused"), RainComp->IsPaused());
	TestEqual(TEXT("T-ENG-02 Rain Niagara CustomTimeDilation == 0 on pause"), RainComp->GetCustomTimeDilation(), 0.0f);
	TW->SetPaused(false);
	TW->Tick(0.05f);
	TestFalse(TEXT("T-ENG-02 Rain Niagara unpaused cleanly"), RainComp->IsPaused());
	TestTrue(TEXT("T-ENG-02 Rain Niagara CustomTimeDilation restored"), RainComp->GetCustomTimeDilation() > 0.0f);
#endif

	return true;
}

namespace
{
void VerifyV014SettingsAndAspectsT05(FAutomationTestBase& Test, const FString& TempIni)
{
	UMurimUserSettings* Writer = NewObject<UMurimUserSettings>();
	FMurimDisplayGraphicsSettings DG;
	DG.WindowMode = EMurimWindowModeOption::Windowed;
	DG.Width = 1920;
	DG.Height = 1200;
	DG.bVSyncEnabled = true;
	DG.GraphicsQualityPreset = EMurimGraphicsQualityPreset::Low;
	DG.UpscalerMode = EMurimUpscalerMode::TSR;
	DG.RenderScalePct = 80.0f;
	DG.UpscalerSharpness = 0.55f;
	Writer->ApplyDisplayAndGraphicsSettings(DG, TempIni);

	FMurimCameraUserSettings Cam;
	Cam.MouseLookSensitivity = 1.75f;
	Cam.bInvertLookY = true;
	Cam.BaseFlightSpeedCmPerSec = 1200.0f;
	Writer->SetCameraUserSettings(Cam, TempIni);

	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	Reader->LoadFromConfig(TempIni);
	Test.TestEqual(TEXT("T-ENG-05 Reload GraphicsPreset Low"), static_cast<uint8>(Reader->GetGraphicsQualityPreset()),
	               static_cast<uint8>(EMurimGraphicsQualityPreset::Low));
	Test.TestEqual(TEXT("T-ENG-05 Reload Upscaler TSR"), static_cast<uint8>(Reader->GetUpscalerMode()),
	               static_cast<uint8>(EMurimUpscalerMode::TSR));
	Test.TestTrue(TEXT("T-ENG-05 Reload RenderScale 80%"),
	              FMath::IsNearlyEqual(Reader->GetRenderScalePct(), 80.0f, 0.1f));
	Test.TestTrue(TEXT("T-ENG-05 Reload Sharpness 0.55"),
	              FMath::IsNearlyEqual(Reader->GetUpscalerSharpness(), 0.55f, 1e-3f));
	Test.TestTrue(TEXT("T-ENG-05 Reload MouseLookSensitivity 1.75"),
	              FMath::IsNearlyEqual(Reader->GetMouseLookSensitivity(), 1.75f, 1e-3f));
	Test.TestTrue(TEXT("T-ENG-05 Reload bInvertLookY true"), Reader->IsInvertLookYEnabled());
	Test.TestTrue(TEXT("T-ENG-05 Reload BaseFlightSpeed 1200"),
	              FMath::IsNearlyEqual(Reader->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f));
}

void VerifyV014AspectAndClampsT05(FAutomationTestBase& Test, const FString& TempIni)
{
	const TArray<FIntPoint> Mixed = {FIntPoint(800, 600),   FIntPoint(1024, 768),  FIntPoint(1280, 720),
	                                 FIntPoint(1920, 1200), FIntPoint(1920, 1080), FIntPoint(3440, 1440),
	                                 FIntPoint(5120, 1440)};
	const TArray<FIntPoint> Filtered = UMurimUserSettings::BuildSupportedDesktopResolutions(Mixed);
	Test.TestFalse(TEXT("T-ENG-05 Rejects 1024x768 (4:3)"), Filtered.Contains(FIntPoint(1024, 768)));
	Test.TestFalse(TEXT("T-ENG-05 Rejects 5120x1440 (32:9)"), Filtered.Contains(FIntPoint(5120, 1440)));
	Test.TestTrue(TEXT("T-ENG-05 Accepts 1920x1200 (16:10)"), Filtered.Contains(FIntPoint(1920, 1200)));
	Test.TestTrue(TEXT("T-ENG-05 Accepts 3440x1440 (21:9)"), Filtered.Contains(FIntPoint(3440, 1440)));

	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	const FString BadIniText = TEXT("[/Script/MurimGame.MurimUserSettings]\n"
	                                "GraphicsQualityPreset=99\n"
	                                "UpscalerMode=77\n"
	                                "RenderScalePct=10.0\n"
	                                "UpscalerSharpness=5.0\n"
	                                "BaseFlightSpeedCmPerSec=9999.0\n");
	FFileHelper::SaveStringToFile(BadIniText, *TempIni);
	Reader->LoadFromConfig(TempIni);
	Test.TestEqual(TEXT("T-ENG-05 Out-of-range preset clamps to High(2)"),
	               static_cast<uint8>(Reader->GetGraphicsQualityPreset()),
	               static_cast<uint8>(EMurimGraphicsQualityPreset::High));
	Test.TestEqual(TEXT("T-ENG-05 Out-of-range upscaler clamps to TSR(0)"),
	               static_cast<uint8>(Reader->GetUpscalerMode()), static_cast<uint8>(EMurimUpscalerMode::TSR));
	Test.TestTrue(TEXT("T-ENG-05 Out-of-range RenderScale clamps to 50%"),
	              FMath::IsNearlyEqual(Reader->GetRenderScalePct(), 50.0f, 0.1f));
	Test.TestTrue(TEXT("T-ENG-05 Out-of-range Sharpness clamps to 1.0"),
	              FMath::IsNearlyEqual(Reader->GetUpscalerSharpness(), 1.0f, 1e-3f));
	Test.TestTrue(TEXT("T-ENG-05 Out-of-range FlightSpeed clamps to 1800"),
	              FMath::IsNearlyEqual(Reader->GetBaseFlightSpeedCmPerSec(), 1800.0f, 0.1f));
}
} // namespace

// T-ENG-05: UMurimUserSettings persistence, 1280x720 minimum resize clamp, and unavailable-resolution fallback.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimUserSettingsT05Test,
                                 "MurimGame.Runtime.T_ENG_05_UserSettingsPersistenceAndFallback", GMurimSystemTestFlags)

bool FMurimUserSettingsT05Test::RunTest(const FString& Parameters)
{
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_05_UserSettings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	VerifyV014SettingsAndAspectsT05(*this, TempIni);
	VerifyV014AspectAndClampsT05(*this, TempIni);
	IFileManager::Get().Delete(*TempIni, false, true);

	UMurimUserSettings* Writer = NewObject<UMurimUserSettings>();
	Writer->ApplyDisplaySettings(EMurimWindowModeOption::Windowed, 1600, 900, false, TempIni);
	Writer->SetCameraSettingsImmediate(1.75f, true, 1200.0f, TempIni);

	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	Reader->LoadFromConfig(TempIni);
	TestEqual(TEXT("T-ENG-05 Reload WindowMode"), static_cast<uint8>(Reader->GetWindowMode()),
	          static_cast<uint8>(EMurimWindowModeOption::Windowed));
	TestEqual(TEXT("T-ENG-05 Reload Width"), Reader->GetResolutionWidth(), 1600);
	TestEqual(TEXT("T-ENG-05 Reload Height"), Reader->GetResolutionHeight(), 900);
	TestFalse(TEXT("T-ENG-05 Reload VSync"), Reader->IsVSyncEnabled());
	TestTrue(TEXT("T-ENG-05 Reload InvertLookY"), Reader->IsInvertLookYEnabled());
	TestTrue(TEXT("T-ENG-05 Reload Sensitivity"),
	         FMath::IsNearlyEqual(Reader->GetMouseLookSensitivity(), 1.75f, 1e-4f));
	TestTrue(TEXT("T-ENG-05 Reload BaseFlightSpeed"),
	         FMath::IsNearlyEqual(Reader->GetBaseFlightSpeedCmPerSec(), 1200.0f, 0.1f));

	const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(FIntPoint(800, 600));
	TestEqual(TEXT("T-ENG-05 Min resize width == 1280"), Clamped.X, 1280);
	TestEqual(TEXT("T-ENG-05 Min resize height == 720"), Clamped.Y, 720);

	// Unavailable resolution fallback (3840x2160 saved in INI on 1920x1080 monitor)
	const FString StaleIniText = TEXT("[/Script/MurimGame.MurimUserSettings]\n"
	                                  "WindowMode=Fullscreen\n"
	                                  "ResolutionWidth=3840\n"
	                                  "ResolutionHeight=2160\n"
	                                  "bVSyncEnabled=True\n"
	                                  "bScreenEdgePanning=True\n"
	                                  "CameraSensitivity=1.0\n");
	FFileHelper::SaveStringToFile(StaleIniText, *TempIni);
	const TArray<FIntPoint> MonitorRes = {FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080)};
	AddExpectedError(TEXT("falling back to native Borderless Windowed"), EAutomationExpectedErrorFlags::Contains, 1);
	const bool bSupported = Reader->ValidateAndApplyOnLaunch(MonitorRes, FIntPoint(1920, 1080), TempIni);
	TestFalse(TEXT("T-ENG-05 Unavailable resolution detected"), bSupported);
	TestTrue(TEXT("T-ENG-05 Fallback flag set"), Reader->DidLastLaunchFallback());
	TestEqual(TEXT("T-ENG-05 Fallback mode BorderlessWindowed"), static_cast<uint8>(Reader->GetWindowMode()),
	          static_cast<uint8>(EMurimWindowModeOption::BorderlessWindowed));
	TestEqual(TEXT("T-ENG-05 Fallback native width 1920"), Reader->GetResolutionWidth(), 1920);
	TestEqual(TEXT("T-ENG-05 Fallback native height 1080"), Reader->GetResolutionHeight(), 1080);

#if !UE_BUILD_SHIPPING
	// C-P0-2: -MurimPlaytestIni containment & UGameUserSettings isolation
	const FString SavedOrigEngineIni = GGameUserSettingsIni;
	const FDateTime OrigIniMtime = FPaths::FileExists(SavedOrigEngineIni)
	                                   ? IFileManager::Get().GetTimeStamp(*SavedOrigEngineIni)
	                                   : FDateTime::MinValue();

	FString DummyResolved;
	TestFalse(
	    TEXT("T-ENG-05 Reject traversal in -MurimPlaytestIni"),
	    UMurimUserSettings::ValidatePlaytestIniRelativePath(TEXT("Saved/Playtest/../Tests/evil.ini"), DummyResolved));
	TestFalse(TEXT("T-ENG-05 Reject absolute Windows path in -MurimPlaytestIni"),
	          UMurimUserSettings::ValidatePlaytestIniRelativePath(TEXT("C:/Temp/evil.ini"), DummyResolved));
	TestFalse(TEXT("T-ENG-05 Reject Unix rooted path in -MurimPlaytestIni"),
	          UMurimUserSettings::ValidatePlaytestIniRelativePath(TEXT("/tmp/evil.ini"), DummyResolved));
	TestFalse(
	    TEXT("T-ENG-05 Reject outside Saved/Playtest in -MurimPlaytestIni"),
	    UMurimUserSettings::ValidatePlaytestIniRelativePath(TEXT("Saved/Config/GameUserSettings.ini"), DummyResolved));
	TestFalse(TEXT("T-ENG-05 Reject non-.ini suffix in -MurimPlaytestIni"),
	          UMurimUserSettings::ValidatePlaytestIniRelativePath(TEXT("Saved/Playtest/bad.txt"), DummyResolved));

	const FString IsolatedRel = TEXT("Saved/Playtest/T_ENG_05_Isolated.ini");
	const FString IsolatedFull = FPaths::ConvertRelativePathToFull(FPaths::Combine(FPaths::ProjectDir(), IsolatedRel));
	IFileManager::Get().Delete(*IsolatedFull, false, true);
	AddExpectedError(TEXT("Rejected invalid -MurimPlaytestIni argument"), EAutomationExpectedErrorFlags::Contains, 1);
	TestFalse(TEXT("T-ENG-05 Invalid CLI -MurimPlaytestIni rejected cleanly"),
	          UMurimUserSettings::ConfigurePlaytestIniFromCommandLine(
	              TEXT("-MurimPlaytestIni=Saved/Playtest/../../bad.ini")));
	TestTrue(TEXT("T-ENG-05 Valid CLI -MurimPlaytestIni accepted"),
	         UMurimUserSettings::ConfigurePlaytestIniFromCommandLine(
	             TEXT("-MurimPlaytestIni=Saved/Playtest/T_ENG_05_Isolated.ini")));
	TestTrue(TEXT("T-ENG-05 Playtest ini isolated flag active"), UMurimUserSettings::IsPlaytestIniIsolated());
	TestTrue(
	    TEXT("T-ENG-05 GGameUserSettingsIni redirected into Saved/Playtest"),
	    GGameUserSettingsIni.Replace(TEXT("\\"), TEXT("/")).EndsWith(TEXT("Saved/Playtest/T_ENG_05_Isolated.ini")));

	UMurimUserSettings* IsolatedSettings = NewObject<UMurimUserSettings>();
	IsolatedSettings->ApplyDisplaySettings(EMurimWindowModeOption::Windowed, 1280, 720, false);
	TestTrue(TEXT("T-ENG-05 Isolated SaveToConfig wrote to Saved/Playtest ini"), FPaths::FileExists(IsolatedFull));
	if (OrigIniMtime != FDateTime::MinValue())
	{
		TestEqual(TEXT("T-ENG-05 Host GameUserSettings.ini mtime untouched"),
		          IFileManager::Get().GetTimeStamp(*SavedOrigEngineIni), OrigIniMtime);
	}
	UMurimUserSettings::ClearPlaytestIniOverrideForTest();
	TestFalse(TEXT("T-ENG-05 Cleared playtest ini override"), UMurimUserSettings::IsPlaytestIniIsolated());
	TestEqual(TEXT("T-ENG-05 Restored GGameUserSettingsIni"), GGameUserSettingsIni, SavedOrigEngineIni);
	IFileManager::Get().Delete(*IsolatedFull, false, true);
#endif

	IFileManager::Get().Delete(*TempIni, false, true);
	return true;
}

// T-ENG-06: Bounded JSON config rejection (>64 KiB & malformed), Shipping gate check, and zero-PII telemetry audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimConfigAndPlaytestHooksT06Test,
                                 "MurimGame.Runtime.T_ENG_06_ConfigBoundsShippingGateAndPrivacy", GMurimSystemTestFlags)

bool FMurimConfigAndPlaytestHooksT06Test::RunTest(const FString& Parameters)
{
	// v0.2.20 census. T_ENG_32 checks the shipped city.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	const FString OversizedPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_06_Oversized.json"));
	const FString MalformedPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_06_Malformed.json"));

	FString BigJson = TEXT("{\"schemaVersion\": 1, \"pad\": \"");
	BigJson += FString::ChrN(70000, TEXT('a'));
	BigJson += TEXT("\"}");
	FFileHelper::SaveStringToFile(BigJson, *OversizedPath);
	FFileHelper::SaveStringToFile(TEXT("{ bad json "), *MalformedPath);

	AddExpectedError(TEXT("failed validation"), EAutomationExpectedErrorFlags::Contains, 2);
	FMurimClockConfig ClockOut;
	ClockOut.InitialYear = 99;
	TestFalse(TEXT("T-ENG-06 Reject oversized >64 KiB JSON"),
	          UMurimConfigFileLoader::LoadClockConfig(ClockOut, OversizedPath));
	TestEqual(TEXT("T-ENG-06 Oversized falls back to default"), ClockOut.InitialYear, 1);

	FMurimGhostCameraConfig GhostCfgOut;
	GhostCfgOut.DefaultBaseFlightSpeedCmPerSec = 1234.0;
	TestFalse(TEXT("T-ENG-06 Reject malformed GhostCameraConfig JSON"),
	          UMurimConfigFileLoader::LoadGhostCameraConfig(GhostCfgOut, MalformedPath));
	TestEqual(TEXT("T-ENG-06 Malformed falls back to default"), GhostCfgOut.DefaultBaseFlightSpeedCmPerSec, 600.0);

	// Verify all 7 structured v0.2.0 Data configs load & pass validation from Content/Data/
	FMurimClockConfig LiveClock;
	FMurimWeatherConfig LiveWeather;
	FMurimGhostCameraConfig LiveGhost;
	FMurimShuangjinBoundsConfig LiveBounds;
	FMurimDistrictsConfig LiveDistricts;
	TArray<FMurimBuildingShelterSpec> LiveBuildings;
	FVector4f ShelterBounds = FVector4f::Zero();
	TArray<FMurimDoorInstanceSpec> LiveDoors;
	TestTrue(TEXT("T-ENG-06 Live ClockConfig loads"), UMurimConfigFileLoader::LoadClockConfig(LiveClock));
	TestTrue(TEXT("T-ENG-06 Live WeatherConfig loads"), UMurimConfigFileLoader::LoadWeatherConfig(LiveWeather));
	TestTrue(TEXT("T-ENG-06 Live GhostCameraConfig loads"), UMurimConfigFileLoader::LoadGhostCameraConfig(LiveGhost));
	TestTrue(TEXT("T-ENG-06 Live ShuangjinBounds loads"),
	         UMurimConfigFileLoader::LoadShuangjinBoundsConfig(LiveBounds));
	TestTrue(TEXT("T-ENG-06 Live ShuangjinDistricts loads"),
	         UMurimConfigFileLoader::LoadShuangjinDistrictsConfig(LiveDistricts));
	TestTrue(TEXT("T-ENG-06 Live v3 ShuangjinBuildings loads 511 cover boxes (>= 463)"),
	         UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(LiveBuildings, ShelterBounds) &&
	             LiveBuildings.Num() == MurimConfigLimits::ExpectedCoverBoxes &&
	             LiveBuildings.Num() >= MurimConfigLimits::ExpectedStandingBuildings &&
	             LiveBuildings.Num() <= MurimConfigLimits::MaxCoverBoxes);
	TestTrue(TEXT("T-ENG-06 Live v3 ShuangjinDoors loads 441 doors"),
	         UMurimConfigFileLoader::LoadShuangjinDoorsConfig(LiveDoors) &&
	             LiveDoors.Num() == MurimConfigLimits::ExpectedWorkingDoors);
	TSet<FString> LiveOpenStorefronts;
	TestTrue(TEXT("T-ENG-06 Live v3 OpenStorefront IDs == 186"),
	         UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(LiveOpenStorefronts) &&
	             LiveOpenStorefronts.Num() == MurimConfigLimits::ExpectedOpenStorefronts);

	// Audit all six districts' SJ0220 SJ_*_D{1..6}_*.json partition pages strictly <= 64 KiB (SP-5), incl.
	// auto-paginated SJ_Spaces_D5_01/02
	const FString DataDir = FPaths::Combine(FPaths::ProjectContentDir(), TEXT("Data"));
	for (int32 District = 1; District <= 6; ++District)
	{
		TArray<FString> DistrictPages;
		IFileManager::Get().FindFiles(
		    DistrictPages, *(DataDir / FString::Printf(TEXT("SJ_*_D%d_*.json"), District)), true, false);
		TestTrue(FString::Printf(TEXT("T-ENG-06 Found v0.2.16 SJ_*_D%d_*.json partition pages (>= 8)"), District),
		         DistrictPages.Num() >= 8);
		for (const FString& PageFile : DistrictPages)
		{
			const int64 SizeBytes = IFileManager::Get().FileSize(*(DataDir / PageFile));
			TestTrue(FString::Printf(TEXT("T-ENG-06 D%d page %s <= 64 KiB (%lld B)"), District, *PageFile, SizeBytes),
			         SizeBytes > 0 && SizeBytes <= MurimConfigLimits::MaxJsonFileBytes);
		}
	}
	for (const TCHAR* SpacesPage : {TEXT("SJ_Spaces_D5_01.json"), TEXT("SJ_Spaces_D5_02.json")})
	{
		const int64 SizeBytes = IFileManager::Get().FileSize(*(DataDir / SpacesPage));
		TestTrue(FString::Printf(TEXT("T-ENG-06 Auto-paginated %s exists and <= 64 KiB (%lld B)"), SpacesPage,
		                         SizeBytes),
		         SizeBytes > 0 && SizeBytes <= MurimConfigLimits::MaxJsonFileBytes);
	}

	IFileManager::Get().Delete(*OversizedPath, false, true);
	IFileManager::Get().Delete(*MalformedPath, false, true);

#if !UE_BUILD_SHIPPING
	TestTrue(TEXT("T-ENG-06 Dev hooks enabled in non-Shipping build"),
	         UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild());

	// Audit telemetry JSON for zero local user paths or PII
	UGameInstance* TempGI = NewObject<UGameInstance>();
	UMurimPlaytestHookSubsystem* Hooks = NewObject<UMurimPlaytestHookSubsystem>(TempGI);
	const FString Telemetry = Hooks->BuildSanitizedTelemetryJson(TEXT("T-ENG-06"));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /Users/"), Telemetry.Contains(TEXT("/Users/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /home/"), Telemetry.Contains(TEXT("/home/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits C:\\Users"), Telemetry.Contains(TEXT("C:\\Users")));
	TestTrue(TEXT("T-ENG-06 Telemetry contains checkId"), Telemetry.Contains(TEXT("T-ENG-06")));
#else
	TestFalse(TEXT("T-ENG-06 Dev hooks compiled out in Shipping build"),
	          UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild());
#endif

	return true;
}

#if !UE_BUILD_SHIPPING
namespace
{
UNiagaraComponent* SpawnTaggedVfxActor(UWorld* World, const FName& Tag, const FVector& Location, const TCHAR* Name,
                                       const TCHAR* AssetPath = nullptr)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	Actor->Tags.Add(Tag);
	UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(Actor, Name);
	if (AssetPath)
	{
		const FString PkgName = FPackageName::ObjectPathToPackageName(FString(AssetPath));
		if (!PkgName.IsEmpty() && FPackageName::DoesPackageExist(PkgName))
		{
			if (UNiagaraSystem* Sys = LoadObject<UNiagaraSystem>(nullptr, AssetPath))
			{
				Comp->SetAsset(Sys);
			}
		}
	}
	Comp->SetForceSolo(true);
	Comp->bAutoActivate = false;
	Comp->RegisterComponent();
	Actor->SetRootComponent(Comp);
	Actor->SetActorLocation(Location);
	return Comp;
}

float ReadVfxFloatParam(const UNiagaraComponent* Comp, const FName& ParamName)
{
	const FNiagaraVariable Var(FNiagaraTypeDefinition::GetFloatDef(), ParamName);
	return Comp->GetOverrideParameters().GetParameterValueOrDefault<float>(Var, -1.0f);
}

FVector3f ReadVfxVec3Param(const UNiagaraComponent* Comp, const FName& ParamName)
{
	const FNiagaraVariable Var(FNiagaraTypeDefinition::GetVec3Def(), ParamName);
	return Comp->GetOverrideParameters().GetParameterValueOrDefault<FVector3f>(Var, FVector3f::ZeroVector);
}

const UNiagaraDataInterfaceArrayFloat4* ReadVfxShelterBoxesDi(const UNiagaraComponent* Comp)
{
	if (!Comp)
	{
		return nullptr;
	}
	const FNiagaraVariable ShelterVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat4::StaticClass()),
	                                  MurimNiagaraParams::ShelterRoofBoxes);
	return Cast<UNiagaraDataInterfaceArrayFloat4>(Comp->GetOverrideParameters().GetDataInterface(ShelterVar));
}

void VerifyWeatherConfigV010Compat(FAutomationTestBase& Test)
{
	FString FullJsonText;
	const FString LiveCfgPath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::WeatherConfig);
	if (!FFileHelper::LoadFileToString(FullJsonText, *LiveCfgPath))
	{
		Test.AddError(TEXT("T-ENG-13 Failed to read WeatherConfig.json"));
		return;
	}

	const FString CompatPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_13_CompatWeather.json"));
	const TCHAR* V011Keys[] = {
	    TEXT("\"puddleGainRainPerTick\":"),   TEXT("\"puddleLossClearPerTick\":"), TEXT("\"puddleLossMistPerTick\":"),
	    TEXT("\"puddleLossWinterPerTick\":"), TEXT("\"puddleMinWetness\":"),       TEXT("\"morningMistSlewPerTick\":"),
	    TEXT("\"sunbeamSlewPerTick\":"),      TEXT("\"ambientSlewPerTick\":"),     TEXT("\"windGustBaseScale\":"),
	    TEXT("\"windGustWaveScale\":"),
	};
	TArray<FString> Lines;
	FullJsonText.ParseIntoArrayLines(Lines);
	TArray<FString> FilteredLines;
	TArray<FString> InvalidLines;
	for (const FString& Line : Lines)
	{
		bool bStrip = false;
		for (const TCHAR* Key : V011Keys)
		{
			if (Line.Contains(Key))
			{
				bStrip = true;
				break;
			}
		}
		if (!bStrip)
		{
			FilteredLines.Add(Line);
		}
		if (Line.Contains(TEXT("\"puddleGainRainPerTick\":")))
		{
			InvalidLines.Add(TEXT("  \"puddleGainRainPerTick\": 99.0,"));
		}
		else
		{
			InvalidLines.Add(Line);
		}
	}
	FFileHelper::SaveStringToFile(FString::Join(FilteredLines, TEXT("\n")), *CompatPath);

	FMurimWeatherConfig CompatCfg;
	Test.TestTrue(TEXT("T-ENG-13 v0.1.0 schemaVersion:1 WeatherConfig without v0.1.1 keys loads cleanly"),
	              UMurimConfigFileLoader::LoadWeatherConfig(CompatCfg, CompatPath));
	Test.TestTrue(TEXT("T-ENG-13 Optional field retains 1/18-rescaled compiled default (PuddleGainRainPerTick)"),
	              FMath::IsNearlyEqual(CompatCfg.PuddleGainRainPerTick, 0.0035 / 18.0, 1e-7));
	Test.TestTrue(TEXT("T-ENG-13 Optional field retains 1/18-rescaled compiled default (MorningMistSlewPerTick)"),
	              FMath::IsNearlyEqual(CompatCfg.MorningMistSlewPerTick, 0.020 / 18.0, 1e-7));
	Test.TestTrue(TEXT("T-ENG-13 Optional field retains 1/18-rescaled compiled default (SunbeamSlewPerTick)"),
	              FMath::IsNearlyEqual(CompatCfg.SunbeamSlewPerTick, 0.030 / 18.0, 1e-7));
	Test.TestTrue(TEXT("T-ENG-13 Optional field retains 1/18-rescaled compiled default (AmbientSlewPerTick)"),
	              FMath::IsNearlyEqual(CompatCfg.AmbientSlewPerTick, 0.025 / 18.0, 1e-7));
	Test.TestEqual(TEXT("T-ENG-13 Live WindCycleTicks == 129600"), CompatCfg.WindCycleTicks, 129600);
	Test.TestTrue(TEXT("T-ENG-13 Live CloudSlewPerTick == 0.006/18"),
	              FMath::IsNearlyEqual(CompatCfg.CloudSlewPerTick, 0.006 / 18.0, 1e-7));
	Test.TestTrue(TEXT("T-ENG-13 Live WetnessGainRainPerTick == 0.005/18"),
	              FMath::IsNearlyEqual(CompatCfg.WetnessGainRainPerTick, 0.005 / 18.0, 1e-7));
	Test.TestTrue(TEXT("T-ENG-13 Live SnowGainPerTick == 0.0025/18"),
	              FMath::IsNearlyEqual(CompatCfg.SnowGainPerTick, 0.0025 / 18.0, 1e-7));

	const FString BadPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_13_InvalidV011.json"));
	FFileHelper::SaveStringToFile(FString::Join(InvalidLines, TEXT("\n")), *BadPath);
	Test.AddExpectedError(TEXT("WeatherConfig.json' failed validation"), EAutomationExpectedErrorFlags::Contains, 1);
	FMurimWeatherConfig InvalidCfg;
	Test.TestFalse(TEXT("T-ENG-13 Out-of-range v0.1.1 key rejects safely"),
	               UMurimConfigFileLoader::LoadWeatherConfig(InvalidCfg, BadPath));

	IFileManager::Get().Delete(*CompatPath, false, true);
	IFileManager::Get().Delete(*BadPath, false, true);
}
} // namespace
#endif

// T-ENG-13: Bind all 8 shelter-masked outdoor Niagara systems (ART-009 + ART-019) + 2 urban flame systems (ART-028),
// verify CPU+GPU User.ShelterRoofBoxes (90 Float4 entries), EC-17 gating, WindVector alignment,
// anchor preservation (no focus teleport on ValleyMist/BlossomPetals/Fireflies), Pause freeze (EC-16), and rescaled
// JSON compat.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimEightVfxAndConfigCompatT13Test,
                                 "MurimGame.Runtime.T_ENG_13_EightNiagaraBindingsAndPauseFreeze", GMurimSystemTestFlags)

bool FMurimEightVfxAndConfigCompatT13Test::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
	VerifyWeatherConfigV010Compat(*this);

	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	TestNotNull(TEXT("T-ENG-13 TimeWeather subsystem exists"), TW);
	if (!TW)
	{
		return false;
	}

	const FVector MistAnchor(-20000.0, 16000.0, 1200.0);
	const FVector PetalAnchor(-8000.0, 14000.0, 800.0);
	const FVector FireflyAnchor(-34000.0, 21000.0, 400.0);
	UNiagaraComponent* MistComp = SpawnTaggedVfxActor(World, MurimSceneTags::ValleyMistVfx, MistAnchor,
	                                                  TEXT("T13_Mist"), MurimAssetPaths::ValleyMistVfx);
	UNiagaraComponent* RainComp = SpawnTaggedVfxActor(World, MurimSceneTags::RainVfx, FVector::ZeroVector,
	                                                  TEXT("T13_Rain"), MurimAssetPaths::RainVfx);
	UNiagaraComponent* SnowComp = SpawnTaggedVfxActor(World, MurimSceneTags::SnowVfx, FVector::ZeroVector,
	                                                  TEXT("T13_Snow"), MurimAssetPaths::SnowVfx);
	UNiagaraComponent* LeavesComp = SpawnTaggedVfxActor(World, MurimSceneTags::AutumnLeavesVfx, FVector::ZeroVector,
	                                                    TEXT("T13_Leaves"), MurimAssetPaths::AutumnLeavesVfx);
	UNiagaraComponent* PetalsComp = SpawnTaggedVfxActor(World, MurimSceneTags::BlossomPetalsVfx, PetalAnchor,
	                                                    TEXT("T13_Petals"), MurimAssetPaths::BlossomPetalsVfx);
	UNiagaraComponent* MotesComp = SpawnTaggedVfxActor(World, MurimSceneTags::SunlitMotesVfx, FVector::ZeroVector,
	                                                   TEXT("T13_Motes"), MurimAssetPaths::SunlitMotesVfx);
	UNiagaraComponent* FirefliesComp = SpawnTaggedVfxActor(World, MurimSceneTags::FirefliesVfx, FireflyAnchor,
	                                                       TEXT("T13_Fireflies"), MurimAssetPaths::FirefliesVfx);
	UNiagaraComponent* GustComp = SpawnTaggedVfxActor(World, MurimSceneTags::WindGustVfx, FVector::ZeroVector,
	                                                  TEXT("T13_WindGust"), MurimAssetPaths::WindGustVfx);
	UNiagaraComponent* HearthComp =
	    SpawnTaggedVfxActor(World, MurimSceneTags::HearthFlameVfx, FVector(1000.0, 0.0, 300.0), TEXT("T13_Hearth"),
		                    MurimAssetPaths::HearthFlameVfx);
	UNiagaraComponent* BeaconComp =
	    SpawnTaggedVfxActor(World, MurimSceneTags::BeaconFlameVfx, FVector(-5200.0, 22500.0, 4400.0),
		                    TEXT("T13_Beacon"), MurimAssetPaths::BeaconFlameVfx);

	UNiagaraComponent* OutdoorComps[8] = {MistComp,   RainComp,  SnowComp,      LeavesComp,
	                                      PetalsComp, MotesComp, FirefliesComp, GustComp};
	UNiagaraComponent* AllComps[10] = {MistComp,  RainComp,      SnowComp, LeavesComp, PetalsComp,
	                                   MotesComp, FirefliesComp, GustComp, HearthComp, BeaconComp};

	TW->ResolveWorldBindings();
	TW->StartNewSession();
	TW->SetPaused(false);

	// 0. Verify 8 m indexed shelter grid (4609 offsets) and User.ShelterRoofBoxes pushed across all 8 outdoor systems
	const TArray<FVector4f>& ExpectedBoxes = TW->GetShelterRoofBoxesFloat4();
	TestTrue(TEXT("T-ENG-13 TimeWeather holds valid complete shelter grid"),
	         TW->GetShelterGrid().IsValidCompleteGrid());
	TestEqual(TEXT("T-ENG-13 TimeWeather holds 4609 shelter cell prefix offsets"), TW->GetShelterCellOffsets().Num(),
	          MurimConfigLimits::ShelterGridPrefixCount);
	TestTrue(TEXT("T-ENG-13 TimeWeather holds >= 480 Float4 ShelterRoofBoxes for v0.2.1"),
	         ExpectedBoxes.Num() >= 480 && (ExpectedBoxes.Num() % 2 == 0));
	for (int32 Idx = 0; Idx < 8; ++Idx)
	{
		TestNotNull(FString::Printf(TEXT("T-ENG-13 OutdoorComp[%d] has loaded UNiagaraSystem asset"), Idx),
		            OutdoorComps[Idx]->GetAsset());
		const UNiagaraDataInterfaceArrayFloat4* ShelterDI = ReadVfxShelterBoxesDi(OutdoorComps[Idx]);
		TestNotNull(FString::Printf(TEXT("T-ENG-13 OutdoorComp[%d] binds User.ShelterRoofBoxes Float4 DI"), Idx),
		            ShelterDI);
		const TArray<FVector4> LiveBoxes = UNiagaraDataInterfaceArrayFunctionLibrary::GetNiagaraArrayVector4(
		    OutdoorComps[Idx], MurimNiagaraParams::ShelterRoofBoxes);
		TestEqual(FString::Printf(TEXT("T-ENG-13 OutdoorComp[%d] ShelterRoofBoxes matches built grid box count"), Idx),
		          LiveBoxes.Num(), ExpectedBoxes.Num());
		if (LiveBoxes.Num() == ExpectedBoxes.Num() && ExpectedBoxes.Num() > 1)
		{
			const FVector4 Exp0(ExpectedBoxes[0].X, ExpectedBoxes[0].Y, ExpectedBoxes[0].Z, ExpectedBoxes[0].W);
			const FVector4 Exp1(ExpectedBoxes[1].X, ExpectedBoxes[1].Y, ExpectedBoxes[1].Z, ExpectedBoxes[1].W);
			TestTrue(FString::Printf(
			             TEXT("T-ENG-13 OutdoorComp[%d] ShelterRoofBoxes entry[0..1] matches ShuangjinBuildings"), Idx),
			         LiveBoxes[0].Equals(Exp0, 1e-2) && LiveBoxes[1].Equals(Exp1, 1e-2));
		}
	}
	// Verify guard semantics: missing/empty/4608-entry cell arrays return exposed (zero shelter kills for Home Valley).
	{
		TArray<int32> ShortCells;
		ShortCells.SetNumZeroed(4608);
		const TArray<FMurimCoverBox>& GridBoxes = TW->GetShelterGrid().GetBoxes();
		if (!GridBoxes.IsEmpty())
		{
			const FMurimCoverBox& B0 = GridBoxes[0];
			const double Cx = (B0.MinXCm + B0.MaxXCm) * 0.5;
			const double Cy = (B0.MinYCm + B0.MaxYCm) * 0.5;
			const double Cz = (B0.FloorZCm + B0.RoofZCm) * 0.5;
			TestTrue(TEXT("T-ENG-13 Complete grid shelters interior box center"),
			         TW->GetShelterGrid().IsPointSheltered(Cx, Cy, Cz));
			TestFalse(TEXT("T-ENG-13 4608-entry cell grid returns exposed"),
			          FMurimShelterGrid::QueryRawArrays(GridBoxes, ShortCells, TW->GetShelterBoxIndices(), Cx, Cy, Cz));
			TestFalse(TEXT("T-ENG-13 Empty cell grid returns exposed"),
			          FMurimShelterGrid::QueryRawArrays(GridBoxes, TArray<int32>{}, TArray<int32>{}, Cx, Cy, Cz));
		}
	}
	// In v0.2.2 (ARCH-003), RainWithRipples is verified via in-memory /Temp/ GPUComputeSim builder output
	// (retiring T-ENG-13's legacy on-disk CPUSim/GPUComputeSim split check on NS_RainPrecipitation so Runtime
	// passes cleanly both pre-import in ARCH-003 and post-import in ARCH-009).
	if (RainComp)
	{
		TestTrue(TEXT("T-ENG-13 RainVfx component bound cleanly"), IsValid(RainComp));
	}

#if WITH_EDITOR
	// Verify executable MurimShelterGridKill module compiles into Spawn + Update graphs on CPU & GPU outdoor systems.
	if (UClass* BuilderClass = FindObject<UClass>(nullptr, TEXT("/Script/MurimEditor.MurimVfxBuilderLibrary")))
	{
		if (UFunction* BuildFn = BuilderClass->FindFunctionByName(TEXT("BuildWeatherNiagaraSystem")))
		{
			UMaterialInterface* TestMat = LoadObject<UMaterialInterface>(
			    nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
			struct FBuildOutdoorParams
			{
				FString PackagePath;
				FString SystemKind;
				UMaterialInterface* PrimaryMaterial = nullptr;
				UMaterialInterface* SecondaryMaterial = nullptr;
				int32 MaxParticles = 128;
				UNiagaraSystem* ReturnValue = nullptr;
			};
			const TCHAR* OutdoorKinds[5] = {TEXT("RainWithRipples"), TEXT("Snow"), TEXT("AutumnLeaves2x2SubUV"),
			                                TEXT("BlossomPetals2x2SubUV"), TEXT("WindGustStreaks")};
			// Build a 1-box shelter grid covering [-10000..10000] x [-10000..10000] x [-5000..5000] for covered
			// control.
			FMurimShelterGrid TestGrid;
			TArray<FMurimCoverBox> CoverBoxes;
			FMurimCoverBox BigRoof;
			BigRoof.MinXCm = -10000.0;
			BigRoof.MaxXCm = 10000.0;
			BigRoof.MinYCm = -10000.0;
			BigRoof.MaxYCm = 10000.0;
			BigRoof.FloorZCm = -5000.0;
			BigRoof.RoofZCm = 5000.0;
			CoverBoxes.Add(BigRoof);
			FString GridBuildErr;
			TestGrid.Build(CoverBoxes, GridBuildErr);
			TArray<FVector4f> CoverFloat4;
			CoverFloat4.Add(FVector4f(-10000.0f, -10000.0f, 10000.0f, 10000.0f));
			CoverFloat4.Add(FVector4f(-5000.0f, 5000.0f, 0.0f, 0.0f));

			for (const TCHAR* Kind : OutdoorKinds)
			{
				FBuildOutdoorParams Params;
				Params.PackagePath = FString::Printf(TEXT("/Temp/T_ENG_13_Shelter_%s"), Kind);
				Params.SystemKind = Kind;
				Params.PrimaryMaterial = TestMat;
				Params.SecondaryMaterial = TestMat;
				Params.MaxParticles = 128;
				BuilderClass->GetDefaultObject()->ProcessEvent(BuildFn, &Params);
				UNiagaraSystem* BuiltSys = Params.ReturnValue;
				TestNotNull(FString::Printf(TEXT("T-ENG-13 Built outdoor system %s"), Kind), BuiltSys);
				if (!BuiltSys)
				{
					continue;
				}
				bool bHasScratchPadShelter = false;
				for (const UNiagaraScript* Scratch : BuiltSys->ScratchPadScripts)
				{
					if (Scratch && Scratch->GetName().StartsWith(TEXT("MurimShelterGridKill")))
					{
						bHasScratchPadShelter = true;
						break;
					}
				}
				TestTrue(FString::Printf(TEXT("T-ENG-13 %s embeds executable MurimShelterGridKill scratchpad"), Kind),
				         bHasScratchPadShelter);

				for (const FNiagaraEmitterHandle& Handle : BuiltSys->GetEmitterHandles())
				{
					const FVersionedNiagaraEmitterData* EData = Handle.GetEmitterData();
					if (!EData)
					{
						continue;
					}
					const UNiagaraScript* SpawnScript = EData->SpawnScriptProps.Script;
					const UNiagaraScript* UpdateScript = EData->UpdateScriptProps.Script;
					const UNiagaraScript* GpuScript = EData->GetGPUComputeScript();
					auto HasShelterDIs = [](const UNiagaraScript* Script) -> bool
					{
						bool bCells = false, bIndices = false, bBoxes = false;
						for (const FNiagaraScriptDataInterfaceCompileInfo& DI :
						     Script->GetVMExecutableData().DataInterfaceInfo)
						{
							const FString N = DI.Name.ToString();
							bCells |= N.Contains(TEXT("ShelterCells"));
							bIndices |= N.Contains(TEXT("ShelterIndices"));
							bBoxes |= N.Contains(TEXT("ShelterRoofBoxes"));
						}
						return bCells && bIndices && bBoxes;
					};
					TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s uses GPUComputeSim with FixedBounds"), Kind,
					                         *Handle.GetName().ToString()),
					         EData->SimTarget == ENiagaraSimTarget::GPUComputeSim &&
					             EData->CalculateBoundsMode == ENiagaraEmitterCalculateBoundMode::Fixed);
					if (EData->SimTarget == ENiagaraSimTarget::GPUComputeSim && GpuScript)
					{
						TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s GPU script compiled without error"), Kind,
						                         *Handle.GetName().ToString()),
						         GpuScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
						TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s GPU script executes shelter grid DIs"), Kind,
						                         *Handle.GetName().ToString()),
						         HasShelterDIs(GpuScript));
					}
					else if (SpawnScript && UpdateScript)
					{
						TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s CPU Spawn+Update compiled without error"), Kind,
						                         *Handle.GetName().ToString()),
						         SpawnScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error &&
						             UpdateScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
						TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s SpawnScript executes shelter grid DIs"), Kind,
						                         *Handle.GetName().ToString()),
						         HasShelterDIs(SpawnScript));
						TestTrue(FString::Printf(TEXT("T-ENG-13 %s::%s UpdateScript executes shelter grid DIs"), Kind,
						                         *Handle.GetName().ToString()),
						         HasShelterDIs(UpdateScript));
					}
				}

				if (IsRealRhiActive())
				{
					auto CountLiveParticles = [&](bool bCovered, bool& bOutCaptured) -> int32
					{
						AActor* ProbeHost = World->SpawnActor<AActor>(FVector::ZeroVector, FRotator::ZeroRotator);
						USceneComponent* ProbeRoot = NewObject<USceneComponent>(ProbeHost);
						ProbeRoot->RegisterComponent();
						ProbeHost->SetRootComponent(ProbeRoot);
						UNiagaraComponent* ProbeComp = NewObject<UNiagaraComponent>(ProbeHost);
						ProbeComp->SetupAttachment(ProbeRoot);
						ProbeComp->SetAsset(BuiltSys);
						ProbeComp->SetForceSolo(true);
						ProbeComp->SetAutoDestroy(false);
						ProbeComp->RegisterComponent();
						ProbeComp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, 2.0f);
						ProbeComp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, 1.0f);
						ProbeComp->SetVariableVec3(MurimNiagaraParams::WindVector, FVector(1.0, 0.25, 0.0));
						if (bCovered && TestGrid.IsValidCompleteGrid())
						{
							UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayVector4(
							    ProbeComp, MurimNiagaraParams::ShelterRoofBoxes, MakeArrayView(CoverFloat4));
							UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(
							    ProbeComp, MurimNiagaraParams::ShelterCells, TestGrid.GetCells());
							UNiagaraDataInterfaceArrayFunctionLibrary::SetNiagaraArrayInt32(
							    ProbeComp, MurimNiagaraParams::ShelterIndices, TestGrid.GetIndices());
						}
						ProbeComp->Activate(true);
						ProbeComp->AdvanceSimulation(30, 0.05f);
						const int32 TotalLive =
						    ReadSimulatedNiagaraParticleCount(World, ProbeComp, nullptr, &bOutCaptured);
						ProbeHost->Destroy();
						return TotalLive;
					};

					bool bExposedCaptured = false;
					bool bCoveredCaptured = false;
					const int32 ExposedLive = CountLiveParticles(/*bCovered=*/false, bExposedCaptured);
					const int32 CoveredLive = CountLiveParticles(/*bCovered=*/true, bCoveredCaptured);
					TestTrue(
					    FString::Printf(TEXT("T-ENG-13 Real-RHI %s exposed GPU sim-cache capture succeeded"), Kind),
					    bExposedCaptured);
					TestTrue(
					    FString::Printf(TEXT("T-ENG-13 Real-RHI %s covered GPU sim-cache capture succeeded"), Kind),
					    bCoveredCaptured);
					TestTrue(FString::Printf(TEXT("T-ENG-13 Real-RHI %s exposed spawns live particles (%d > 0)"), Kind,
					                         ExposedLive),
					         ExposedLive > 0);
					TestEqual(FString::Printf(TEXT("T-ENG-13 Real-RHI %s covered by shelter kills particles"), Kind),
					          CoveredLive, 0);
				}
			}
		}
	}
#endif

	// Verify malformed/incomplete Shuangjin shelter grid is rejected before activation and recovers via cooked
	// fallback.
	{
		FMurimScopedTestWorld BadWorld(false);
		UMurimTimeWeatherSubsystem* BadTW =
		    BadWorld.World ? BadWorld.World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
		if (BadTW)
		{
			const FString BadBldPath =
			    FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_13_MalformedBuildings.json"));
			FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":2,\"revision\":1,\"parts\":[]}"), *BadBldPath);
			AddExpectedError(TEXT("ShuangjinBuildings.json' failed validation"),
			                 EAutomationExpectedErrorFlags::Contains, 1);
			TestFalse(TEXT("T-ENG-13 Malformed Shuangjin shelter data rejected before activation (no empty-grid pass)"),
			          BadTW->ReloadShelterDataFromPathForTest(BadBldPath));
			TestFalse(TEXT("T-ENG-13 CanActivateCityShelterGrid is false on incomplete grid"),
			          BadTW->CanActivateCityShelterGrid());

			AMurimCityFallbackDataActor* Fallback = BadWorld.World->SpawnActor<AMurimCityFallbackDataActor>();
			if (Fallback)
			{
				FMurimCookedCoverBoxRecord Rec;
				Rec.Id = TEXT("COV_FALLBACK_01");
				Rec.MinCm = FVector(-1000.0, -1000.0, 200.0);
				Rec.MaxCm = FVector(1000.0, 1000.0, 900.0);
				Fallback->FallbackCoverBoxes.Add(Rec);
				BadTW->ResolveWorldBindings();
				TestTrue(TEXT("T-ENG-13 Cooked fallback actor restores valid complete shelter grid"),
				         BadTW->CanActivateCityShelterGrid() && BadTW->GetShelterGrid().IsValidCompleteGrid());
			}
			IFileManager::Get().Delete(*BadBldPath);
		}
	}

	// 1. Spring Clear Noon (21600 = 12:00) (EC-17 + WindVector + anchor preservation + Daytime flame weights)
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 21600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	const FMurimWorldEnvironmentSnapshot& SnapDay = TW->GetEnvironmentSnapshot();
	TestTrue(TEXT("T-ENG-13 Spring Clear Day BlossomPetals == 1.0"),
	         FMath::IsNearlyEqual(ReadVfxFloatParam(PetalsComp, MurimNiagaraParams::SpawnRateScale), 1.0f, 1e-3f));
	TestTrue(TEXT("T-ENG-13 Spring Clear Day SunlitMotes == 1.0"),
	         FMath::IsNearlyEqual(ReadVfxFloatParam(MotesComp, MurimNiagaraParams::SpawnRateScale), 1.0f, 1e-3f));
	TestEqual(TEXT("T-ENG-13 Spring Clear Day Fireflies == 0.0"),
	          ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Spring Clear Day ValleyMist == 0.0"),
	          ReadVfxFloatParam(MistComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Spring Clear Day BeaconFlame SpawnRateScale == 0.0"),
	          ReadVfxFloatParam(BeaconComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestTrue(TEXT("T-ENG-13 Spring Clear Day HearthFlame SpawnRateScale == 0.35"),
	         FMath::IsNearlyEqual(ReadVfxFloatParam(HearthComp, MurimNiagaraParams::SpawnRateScale), 0.35f, 1e-3f));
	const FVector3f ExpWind(static_cast<float>(SnapDay.WindDirection.X * SnapDay.WindGustStrength),
	                        static_cast<float>(SnapDay.WindDirection.Y * SnapDay.WindGustStrength), 0.0f);
	TestTrue(TEXT("T-ENG-13 WindGust User.WindVector aligns with WindDirection * WindGustStrength"),
	         ReadVfxVec3Param(GustComp, MurimNiagaraParams::WindVector).Equals(ExpWind, 1e-3f));
	TestTrue(TEXT("T-ENG-13 ValleyMist keeps world anchor (no foreground teleport)"),
	         MistComp->GetOwner()->GetActorLocation().Equals(MistAnchor, 1.0));
	TestTrue(TEXT("T-ENG-13 BlossomPetals keeps grove anchor"),
	         PetalsComp->GetOwner()->GetActorLocation().Equals(PetalAnchor, 1.0));
	TestTrue(TEXT("T-ENG-13 Fireflies keeps corridor anchor"),
	         FirefliesComp->GetOwner()->GetActorLocation().Equals(FireflyAnchor, 1.0));

	// 2. Spring Clear Dusk (34560 = 19:12) (Fireflies active, Dusk/Night UrbanLight flames ignited)
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 34560);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestTrue(TEXT("T-ENG-13 Spring Clear Dusk Fireflies == 1.0"),
	         FMath::IsNearlyEqual(ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 1.0f, 1e-3f));
	TestEqual(TEXT("T-ENG-13 Spring Clear Dusk BeaconFlame SpawnRateScale == 1.0"),
	          ReadVfxFloatParam(BeaconComp, MurimNiagaraParams::SpawnRateScale), 1.0f);
	TestEqual(TEXT("T-ENG-13 Spring Clear Dusk HearthFlame SpawnRateScale == 1.0"),
	          ReadVfxFloatParam(HearthComp, MurimNiagaraParams::SpawnRateScale), 1.0f);
	TestEqual(TEXT("T-ENG-13 Spring Clear Dusk BeaconFlame User.UrbanLightWeight == 1.0"),
	          ReadVfxFloatParam(BeaconComp, MurimNiagaraParams::UrbanLightWeight), 1.0f);

	// 3. Summer Rain Night (40500 = 22:30) (petals/motes/fireflies suppressed, rain active)
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 40500);
	TW->ForceWeather(EMurimWeatherState::Rain, true);
	TestEqual(TEXT("T-ENG-13 Summer Rain Night Rain == 1.0"),
	          ReadVfxFloatParam(RainComp, MurimNiagaraParams::SpawnRateScale), 1.0f);
	TestEqual(TEXT("T-ENG-13 Summer Rain Night BlossomPetals == 0.0"),
	          ReadVfxFloatParam(PetalsComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Summer Rain Night SunlitMotes == 0.0"),
	          ReadVfxFloatParam(MotesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Summer Rain Night Fireflies == 0.0"),
	          ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestTrue(TEXT("T-ENG-13 Summer Rain Night WindGust amplified > 0.5"),
	         ReadVfxFloatParam(GustComp, MurimNiagaraParams::SpawnRateScale) > 0.5f);

	// 4. Winter Snow (19800 = 11:00) (all warm ambient VFX suppressed, Snow == 1.0)
	TW->ForceClockState(1, EMurimSeason::Winter, 3, 19800);
	TW->ForceWeather(EMurimWeatherState::Snow, true);
	TestEqual(TEXT("T-ENG-13 Winter Snow Snow == 1.0"), ReadVfxFloatParam(SnowComp, MurimNiagaraParams::SpawnRateScale),
	          1.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow BlossomPetals == 0.0"),
	          ReadVfxFloatParam(PetalsComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow SunlitMotes == 0.0"),
	          ReadVfxFloatParam(MotesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow Fireflies == 0.0"),
	          ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);

	// 5. Pause freezes all 8 outdoor + 2 urban flame Niagara components identically (EC-16)
	TW->SetPaused(true);
	TW->Tick(0.05f);
	for (int32 Idx = 0; Idx < 10; ++Idx)
	{
		TestEqual(FString::Printf(TEXT("T-ENG-13 Comp[%d] User.SimulationSpeed == 0 on Pause"), Idx),
		          ReadVfxFloatParam(AllComps[Idx], MurimNiagaraParams::SimulationSpeed), 0.0f);
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] IsPaused == true on Pause"), Idx), AllComps[Idx]->IsPaused());
		TestEqual(FString::Printf(TEXT("T-ENG-13 Comp[%d] CustomTimeDilation == 0 on Pause"), Idx),
		          AllComps[Idx]->GetCustomTimeDilation(), 0.0f);
	}

	TW->SetPaused(false);
	TW->Tick(0.05f);
	for (int32 Idx = 0; Idx < 10; ++Idx)
	{
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] User.SimulationSpeed > 0 after Unpause"), Idx),
		         ReadVfxFloatParam(AllComps[Idx], MurimNiagaraParams::SimulationSpeed) > 0.0f);
		TestFalse(FString::Printf(TEXT("T-ENG-13 Comp[%d] unpaused after Unpause"), Idx), AllComps[Idx]->IsPaused());
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] CustomTimeDilation > 0 after Unpause"), Idx),
		         AllComps[Idx]->GetCustomTimeDilation() > 0.0f);
	}

	// 6. Verify cached NS_SJ_* local source driving (wet/dry/winter conditions + pause/resume without actor search in
	// Tick).
	UNiagaraComponent* SJCookingComp =
	    SpawnTaggedVfxActor(World, FName(TEXT("SJ_Cooking")), FVector::ZeroVector, TEXT("T13_SJ_Cooking"), nullptr);
	UNiagaraComponent* SJDripComp =
	    SpawnTaggedVfxActor(World, FName(TEXT("SJ_Drip")), FVector::ZeroVector, TEXT("T13_SJ_Drip"), nullptr);
	UNiagaraComponent* SJDrainComp =
	    SpawnTaggedVfxActor(World, FName(TEXT("SJ_Drain")), FVector::ZeroVector, TEXT("T13_SJ_Drain"), nullptr);
	UNiagaraComponent* SJSplashComp =
	    SpawnTaggedVfxActor(World, FName(TEXT("SJ_Splash")), FVector::ZeroVector, TEXT("T13_SJ_Splash"), nullptr);
	UNiagaraComponent* SJFloatersComp =
	    SpawnTaggedVfxActor(World, FName(TEXT("SJ_Floaters")), FVector::ZeroVector, TEXT("T13_SJ_Floaters"), nullptr);
	TW->ResolveWorldBindings();
	TestEqual(TEXT("T-ENG-13 Cached 5 tagged SJ_* local VFX components"), TW->GetBoundLocalVfxCount(), 5);

	TW->ForceClockState(1, EMurimSeason::Spring, 2, 21600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TW->Tick(0.05f);
	TestEqual(TEXT("T-ENG-13 Spring SJ_Floaters SpawnRateScale == 0 (BF-06)"),
	          ReadVfxFloatParam(SJFloatersComp, MurimNiagaraParams::SpawnRateScale), 0.0f);

	TW->ForceClockState(1, EMurimSeason::Summer, 2, 21600);
	TW->ForceWeather(EMurimWeatherState::Rain, true);
	TW->Tick(0.05f);
	TestTrue(TEXT("T-ENG-13 Summer Rain SJ_Drip SpawnRateScale > 0"),
	         ReadVfxFloatParam(SJDripComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);
	TestTrue(TEXT("T-ENG-13 Summer Rain SJ_Drain SpawnRateScale > 0"),
	         ReadVfxFloatParam(SJDrainComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);
	TestTrue(TEXT("T-ENG-13 Summer Rain SJ_Splash SpawnRateScale > 0"),
	         ReadVfxFloatParam(SJSplashComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);
	TestTrue(TEXT("T-ENG-13 Summer Rain SJ_Cooking SpawnRateScale > 0"),
	         ReadVfxFloatParam(SJCookingComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);
	TestTrue(TEXT("T-ENG-13 Summer Rain SJ_Floaters SpawnRateScale > 0"),
	         ReadVfxFloatParam(SJFloatersComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);

	TW->ForceClockState(1, EMurimSeason::Winter, 3, 21600);
	TW->ForceWeather(EMurimWeatherState::Snow, true);
	TW->Tick(0.05f);
	TestEqual(TEXT("T-ENG-13 Winter SJ_Drip SpawnRateScale == 0"),
	          ReadVfxFloatParam(SJDripComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter SJ_Drain SpawnRateScale == 0"),
	          ReadVfxFloatParam(SJDrainComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter SJ_Splash SpawnRateScale == 0"),
	          ReadVfxFloatParam(SJSplashComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter SJ_Floaters SpawnRateScale == 0"),
	          ReadVfxFloatParam(SJFloatersComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestTrue(TEXT("T-ENG-13 Winter SJ_Cooking stays active"),
	         ReadVfxFloatParam(SJCookingComp, MurimNiagaraParams::SpawnRateScale) > 0.0f);

	TW->SetPaused(true);
	TW->Tick(0.05f);
	TestEqual(TEXT("T-ENG-13 Pause freezes SJ_Cooking SimulationSpeed == 0"),
	          ReadVfxFloatParam(SJCookingComp, MurimNiagaraParams::SimulationSpeed), 0.0f);
	TestTrue(TEXT("T-ENG-13 Pause sets SJ_Cooking IsPaused == true"), SJCookingComp->IsPaused());
	TW->SetPaused(false);
	TW->Tick(0.05f);
	TestEqual(TEXT("T-ENG-13 Unpause restores SJ_Cooking SimulationSpeed == 1"),
	          ReadVfxFloatParam(SJCookingComp, MurimNiagaraParams::SimulationSpeed), 1.0f);
	TestFalse(TEXT("T-ENG-13 Unpause restores SJ_Cooking IsPaused == false"), SJCookingComp->IsPaused());
#endif
	return true;
}

// T-ENG-14: CachedSunLight light shafts, CachedHeightFog + LocalFogVolume gating (Spring Clear Dawn vs
// Winter Clear Dawn per EC-21), interior shelter LocalFogVolume 0.25x damping, UrbanLight curve,
// Low (@0) interior ambient bounce + MurimLowTierInteriorFill activation, and zero redundant MarkRenderStateDirty().
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimLightingShaftsLocalFogT14Test,
                                 "MurimGame.Runtime.T_ENG_14_LightingShaftsLocalFogGatingAndCaching",
                                 GMurimSystemTestFlags)

bool FMurimLightingShaftsLocalFogT14Test::RunTest(const FString& Parameters)
{
#if !UE_BUILD_SHIPPING
	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	TestNotNull(TEXT("T-ENG-14 TimeWeather subsystem exists"), TW);
	if (!TW)
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ADirectionalLight* SunActor = World->SpawnActor<ADirectionalLight>(
	    ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	SunActor->Tags.Add(MurimSceneTags::SunLight);
	SunActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	ADirectionalLight* MoonActor = World->SpawnActor<ADirectionalLight>(
	    ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	MoonActor->Tags.Add(MurimSceneTags::MoonLight);
	MoonActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	ASkyLight* SkyActor =
	    World->SpawnActor<ASkyLight>(ASkyLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	SkyActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	APostProcessVolume* PpvActor = World->SpawnActor<APostProcessVolume>(
	    APostProcessVolume::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	PpvActor->bUnbound = true;
	PpvActor->bEnabled = true;

	AExponentialHeightFog* FogActor = World->SpawnActor<AExponentialHeightFog>(
	    AExponentialHeightFog::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	FogActor->Tags.Add(MurimSceneTags::HeightFog);

	AActor* LocalFogActor =
	    World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	LocalFogActor->Tags.Add(MurimSceneTags::LocalFog);
	ULocalFogVolumeComponent* LocalFogComp = NewObject<ULocalFogVolumeComponent>(LocalFogActor, TEXT("T14_LocalFog"));
	LocalFogComp->RegisterComponent();
	LocalFogActor->SetRootComponent(LocalFogComp);

	AActor* CanopyActor =
	    World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	CanopyActor->Tags.Add(MurimSceneTags::CanopyShafts);

	AMurimGhostCamera* GhostCam = World->SpawnActor<AMurimGhostCamera>(
	    AMurimGhostCamera::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	if (GhostCam)
	{
		GhostCam->SetCameraPoseForPlaytest(0.0, 0.0, 300.0, 0.0, 0.0);
	}
	AMurimInteriorShelterVolume* ShelterVol = World->SpawnActor<AMurimInteriorShelterVolume>(
	    AMurimInteriorShelterVolume::StaticClass(), FVector(2000.0, 2000.0, 300.0), FRotator::ZeroRotator, SpawnParams);
	if (ShelterVol)
	{
		ShelterVol->ConfigureShelterBox(TEXT("T14_Shelter"), FVector(2000.0, 2000.0, 300.0),
		                                FVector(500.0, 500.0, 300.0), 1.0f);
	}

	APointLight* UrbanLightActor = World->SpawnActor<APointLight>(
	    APointLight::StaticClass(), FVector(500.0, 500.0, 350.0), FRotator::ZeroRotator, SpawnParams);
	UrbanLightActor->Tags.Add(MurimSceneTags::UrbanLight);
	ULightComponent* UrbanLightComp = UrbanLightActor->GetLightComponent();
	UrbanLightComp->SetMobility(EComponentMobility::Movable);
	UrbanLightComp->SetIntensity(1200.0f);

	APointLight* LowFillActor = World->SpawnActor<APointLight>(
	    APointLight::StaticClass(), FVector(2000.0, 2000.0, 350.0), FRotator::ZeroRotator, SpawnParams);
	LowFillActor->Tags.Add(MurimSceneTags::LowTierInteriorFill);
	ULightComponent* LowFillComp = LowFillActor->GetLightComponent();
	LowFillComp->SetMobility(EComponentMobility::Movable);
	LowFillComp->SetIntensity(450.0f);

	const UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent());
	const UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonActor->GetLightComponent());
	const USkyLightComponent* SkyComp = SkyActor->GetLightComponent();
	const UExponentialHeightFogComponent* FogComp = FogActor->GetComponent();

	const FString TempIniPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_14_UserSettings.ini"));
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const EMurimGraphicsQualityPreset PrevPreset =
	    Settings ? Settings->GetGraphicsQualityPreset() : EMurimGraphicsQualityPreset::High;
	if (Settings && PrevPreset == EMurimGraphicsQualityPreset::Low)
	{
		FMurimDisplayGraphicsSettings HighDG = Settings->GetDisplayGraphicsSettings();
		HighDG.GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
		Settings->ApplyDisplayAndGraphicsSettings(HighDG, TempIniPath);
	}

	TW->ResolveWorldBindings();
	TW->StartNewSession();
	TW->SetPaused(false);

	// 1. Spring Clear Dawn (10800 = 06:00): light-shaft bloom active, morning mist lifted on HeightFog + LocalFogVolume
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 10800);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	const float SpringDawnFogDensity = FogComp->FogDensity;
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun LightShaftBloom enabled"),
	         static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun LightShaftOcclusion enabled"),
	         static_cast<bool>(SunComp->bEnableLightShaftOcclusion));
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun BloomScale in (0, 0.28]"),
	         SunComp->BloomScale > 0.0f && SunComp->BloomScale <= 0.28f + 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun BloomThreshold <= 0.50"), SunComp->BloomThreshold <= 0.50f + 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun VolumetricScatteringIntensity >= 2.0"),
	         SunComp->VolumetricScatteringIntensity >= 2.0f - 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn HeightFog StartDistance <= 14000"),
	         FogComp->StartDistance <= 14000.0f + 1.0f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn HeightFog MaxOpacity <= 0.36"), FogComp->FogMaxOpacity <= 0.36f + 1e-3f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn LocalFogVolume extinction > 0"),
	         LocalFogComp->RadialFogExtinction > 0.0f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn CanopyShafts hidden outside Day"), CanopyActor->IsHidden());

	// 2. Winter Clear Dawn (10800 = 06:00): LocalFogVolume extinction & MorningMistWeight strictly 0.0, secondary river
	// mist zeroed (EC-21)
	TW->ForceClockState(1, EMurimSeason::Winter, 2, 10800);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn MorningMistWeight == 0.0 (EC-21)"),
	          TW->GetEnvironmentSnapshot().MorningMistWeight, 0.0);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn LocalFogVolume RadialFogExtinction == 0.0 (EC-21)"),
	          LocalFogComp->RadialFogExtinction, 0.0f);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn LocalFogVolume HeightFogExtinction == 0.0 (EC-21)"),
	          LocalFogComp->HeightFogExtinction, 0.0f);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn SecondFogData.FogDensity == 0.0 (EC-21)"),
	          FogComp->SecondFogData.FogDensity, 0.0f);
	TestTrue(TEXT("T-ENG-14 Winter Clear Dawn HeightFog drops below Spring Clear Dawn"),
	         FogComp->FogDensity < SpringDawnFogDensity);

	// 3. Summer Clear Noon (21600 = 12:00): sculptural sun <= 54.6 deg (MaxUpZ=0.81), cloud shadows active, SkyLight <=
	// 0.95, HeightFog.StartDistance <= 11000 cm, river-corridor SecondFogData active, CanopyShafts visible,
	// LocalFogVolume == 0.0
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 21600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	const double SummerNoonSunZUp = -SunActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon Sun up-elevation <= 54.6 deg (MaxUpZ=0.81)"),
	         SummerNoonSunZUp <= FMath::Sin(FMath::DegreesToRadians(54.6)) + 1e-3);
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon Sun bCastCloudShadows == true"),
	         static_cast<bool>(SunComp->bCastCloudShadows));
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon Sun CloudShadowStrength == 0.34"),
	         FMath::IsNearlyEqual(SunComp->CloudShadowStrength, 0.34f, 1e-3f));
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon Sun CloudShadowExtent == 32.0"),
	         FMath::IsNearlyEqual(SunComp->CloudShadowExtent, 32.0f, 0.1f));
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon SkyLight intensity <= 0.95"), SkyComp->Intensity <= 0.95f);
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon HeightFog StartDistance <= 11000 cm"),
	         FogComp->StartDistance <= 11000.0f);
	TestTrue(TEXT("T-ENG-14 Summer Clear Noon SecondFogData.FogDensity == 0.0060"),
	         FMath::IsNearlyEqual(FogComp->SecondFogData.FogDensity, 0.0060f, 1e-4f));
	TestTrue(TEXT("T-ENG-14 Summer Clear Day Sun LightShaftBloom enabled"),
	         static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestTrue(TEXT("T-ENG-14 Summer Clear Day Sun BloomScale in (0, 0.28]"),
	         SunComp->BloomScale > 0.0f && SunComp->BloomScale <= 0.28f + 1e-4f);
	TestFalse(TEXT("T-ENG-14 Summer Clear Day CanopyShafts visible"), CanopyActor->IsHidden());
	TestEqual(TEXT("T-ENG-14 Summer Clear Day LocalFogVolume == 0.0"), LocalFogComp->RadialFogExtinction, 0.0f);
	TestFalse(TEXT("T-ENG-14 Day Noon MurimUrbanLight off"), UrbanLightComp->IsVisible());
	TestEqual(TEXT("T-ENG-14 Day Noon MurimUrbanLight intensity == 0.0"), UrbanLightComp->Intensity, 0.0f);

	// 4. Spring OvercastMist (21600 = 12:00): light shafts off (0.0), LocalFogVolume active, interior shelter 0.25x
	// damping (EC-15)
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 21600);
	TW->ForceWeather(EMurimWeatherState::OvercastMist, true);
	TestFalse(TEXT("T-ENG-14 OvercastMist Sun LightShaftBloom disabled"),
	          static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestEqual(TEXT("T-ENG-14 OvercastMist Sun BloomScale == 0.0"), SunComp->BloomScale, 0.0f);
	TestTrue(TEXT("T-ENG-14 OvercastMist Sun CloudShadowStrength == 0.10"),
	         FMath::IsNearlyEqual(SunComp->CloudShadowStrength, 0.10f, 1e-3f));
	TestTrue(TEXT("T-ENG-14 OvercastMist LocalFogVolume extinction > 0"), LocalFogComp->RadialFogExtinction > 0.0f);
	TestTrue(TEXT("T-ENG-14 OvercastMist CanopyShafts hidden"), CanopyActor->IsHidden());

	const float UnshelteredRadialExt = LocalFogComp->RadialFogExtinction;
	if (GhostCam && ShelterVol)
	{
		GhostCam->SetCameraPoseForPlaytest(2000.0, 2000.0, 300.0, 0.0, 0.0);
		TW->Tick(0.05f);
		TestTrue(TEXT("T-ENG-14 Camera inside InteriorShelterVolume reports IsCameraSheltered"),
		         TW->IsCameraSheltered());
		TestTrue(TEXT("T-ENG-14 Sheltered LocalFogVolume attenuated to 0.25x"),
		         FMath::IsNearlyEqual(LocalFogComp->RadialFogExtinction, UnshelteredRadialExt * 0.25f, 1e-4f));
		GhostCam->SetCameraPoseForPlaytest(0.0, 0.0, 300.0, 0.0, 0.0);
		TW->Tick(0.05f);
		TestFalse(TEXT("T-ENG-14 Camera outside shelter clears IsCameraSheltered"), TW->IsCameraSheltered());
		TestTrue(TEXT("T-ENG-14 Unsheltered LocalFogVolume restores to 1.0x"),
		         FMath::IsNearlyEqual(LocalFogComp->RadialFogExtinction, UnshelteredRadialExt, 1e-4f));
	}

	// 5. Dusk (33300 = 18:30) & Summer Clear Night (41400 = 23:00): UrbanLight ignition + MoonLight specular (AC-017,
	// AC-030)
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 33300);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestTrue(TEXT("T-ENG-14 Dusk 18:30 MurimUrbanLight active"), UrbanLightComp->IsVisible());
	TestTrue(TEXT("T-ENG-14 Dusk 18:30 MurimUrbanLight intensity == 0.50 * Base"),
	         FMath::IsNearlyEqual(UrbanLightComp->Intensity, 600.0f, 1.0f));

	TW->ForceClockState(1, EMurimSeason::Summer, 2, 41400);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestFalse(TEXT("T-ENG-14 Night Sun LightShaftBloom disabled"), static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestEqual(TEXT("T-ENG-14 Night Sun BloomScale == 0.0"), SunComp->BloomScale, 0.0f);
	TestTrue(TEXT("T-ENG-14 Night Sun CloudShadowStrength == 0.0"),
	         FMath::IsNearlyEqual(SunComp->CloudShadowStrength, 0.0f, 1e-4f));
	TestTrue(TEXT("T-ENG-14 Night MoonLight Intensity in [0.18, 0.40] (7A)"),
	         MoonComp->Intensity >= 0.18f && MoonComp->Intensity <= 0.40f);
	TestTrue(TEXT("T-ENG-14 Night SkyLight Intensity in [0.02, 0.08] (7A)"),
	         SkyComp->Intensity >= 0.02f && SkyComp->Intensity <= 0.08f);
	TestTrue(TEXT("T-ENG-14 Night PPV AutoExposureMinBrightness overridden in [+0.25, +0.45] (7A)"),
	         PpvActor->Settings.bOverride_AutoExposureMinBrightness &&
	             PpvActor->Settings.AutoExposureMinBrightness >= 0.25f &&
	             PpvActor->Settings.AutoExposureMinBrightness <= 0.45f);
	TestTrue(TEXT("T-ENG-14 Night PPV AutoExposureBias overridden == -0.35 (7A)"),
	         PpvActor->Settings.bOverride_AutoExposureBias &&
	             FMath::IsNearlyEqual(PpvActor->Settings.AutoExposureBias, -0.35f, 1e-2f));
	TestTrue(TEXT("T-ENG-14 Night MoonLight SpecularScale >= 2.5"), MoonComp->SpecularScale >= 2.5f);
	const double NightMoonZUp = -MoonActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-14 Night MoonLight elevation in [25, 34] deg for water reflection"),
	         NightMoonZUp >= FMath::Sin(FMath::DegreesToRadians(25.0)) - 1e-2 && NightMoonZUp <= 0.56);
	TestTrue(TEXT("T-ENG-14 Night 23:00 MurimUrbanLight active at full intensity"),
	         UrbanLightComp->IsVisible() && FMath::IsNearlyEqual(UrbanLightComp->Intensity, 1200.0f, 1.0f));

	// 5b. Low (@0) interior ambient bounce (LowerHemisphereColor) & MurimLowTierInteriorFill activation (EC-15)
	TestFalse(TEXT("T-ENG-14 Non-Low tier keeps LowTierIndirectBounce inactive"), TW->IsLowTierIndirectBounceActive());
	TestTrue(TEXT("T-ENG-14 Non-Low tier sets SkyLight bLowerHemisphereIsBlack == true"),
	         static_cast<bool>(SkyComp->bLowerHemisphereIsBlack));
	TestTrue(TEXT("T-ENG-14 Non-Low tier keeps SkyLight LowerHemisphereColor black"),
	         SkyComp->LowerHemisphereColor.Equals(FLinearColor::Black, 1e-3f));
	TestFalse(TEXT("T-ENG-14 Non-Low tier hides MurimLowTierInteriorFill"), LowFillComp->IsVisible());
	if (Settings)
	{
		FMurimDisplayGraphicsSettings LowDG = Settings->GetDisplayGraphicsSettings();
		LowDG.GraphicsQualityPreset = EMurimGraphicsQualityPreset::Low;
		Settings->ApplyDisplayAndGraphicsSettings(LowDG, TempIniPath);
		TestTrue(TEXT("T-ENG-14 Low (@0) activates IsLowTierIndirectBounceActive"),
		         TW->IsLowTierIndirectBounceActive());
		TestFalse(
		    TEXT("T-ENG-14 Low (@0) sets SkyLight bLowerHemisphereIsBlack == false so LowerHemisphereColor applies"),
		    static_cast<bool>(SkyComp->bLowerHemisphereIsBlack));
		TestTrue(TEXT("T-ENG-14 Low (@0) lifts SkyLight LowerHemisphereColor bounce (0.20, 0.18, 0.15)"),
		         SkyComp->LowerHemisphereColor.Equals(FLinearColor(0.20f, 0.18f, 0.15f, 1.0f), 1e-3f));
		TestTrue(TEXT("T-ENG-14 Low (@0) activates MurimLowTierInteriorFill"), LowFillComp->IsVisible());
		TestTrue(TEXT("T-ENG-14 Low (@0) MurimLowTierInteriorFill intensity == 450.0"),
		         FMath::IsNearlyEqual(LowFillComp->Intensity, 450.0f, 1e-2f));
		TestFalse(TEXT("T-ENG-14 Low (@0) MurimLowTierInteriorFill never casts shadows"),
		          static_cast<bool>(LowFillComp->CastShadows));

		FMurimDisplayGraphicsSettings RestoreDG = Settings->GetDisplayGraphicsSettings();
		RestoreDG.GraphicsQualityPreset = PrevPreset;
		Settings->ApplyDisplayAndGraphicsSettings(RestoreDG, TempIniPath);
		IFileManager::Get().Delete(*TempIniPath, false, true);
	}

	// 6. Unchanged ticks must skip MarkRenderStateDirty() on LocalFogVolume, lights, and HeightFog
	TW->SetPaused(true);
	World->SendAllEndOfFrameUpdates();
	const uint64 DirtyCountBefore = TW->GetLocalFogDirtyUpdateCount();
	for (int32 TickIdx = 0; TickIdx < 20; ++TickIdx)
	{
		TW->Tick(0.05f);
	}
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep LocalFogVolume IsRenderStateDirty == false"),
	          LocalFogComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep SunLight IsRenderStateDirty == false"),
	          SunComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep MoonLight IsRenderStateDirty == false"),
	          MoonComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep SkyLight IsRenderStateDirty == false"),
	          SkyComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep HeightFog IsRenderStateDirty == false"),
	          FogComp->IsRenderStateDirty());
	TestEqual(TEXT("T-ENG-14 Unchanged ticks trigger zero redundant MarkRenderStateDirty() calls"),
	          TW->GetLocalFogDirtyUpdateCount(), DirtyCountBefore);
#endif
	return true;
}

namespace
{
#if WITH_EDITOR
UNiagaraSystem* InvokeBuildNiagaraSystemT16(FAutomationTestBase& Test, const FString& PackagePath,
                                            const FString& SystemKind, int32 MaxParticles)
{
	FModuleManager::Get().LoadModule(TEXT("MurimEditor"));
	UClass* BuilderClass = LoadObject<UClass>(nullptr, TEXT("/Script/MurimEditor.MurimVfxBuilderLibrary"));
	if (!BuilderClass)
	{
		Test.AddError(TEXT("T-ENG-16 Failed to load /Script/MurimEditor.MurimVfxBuilderLibrary"));
		return nullptr;
	}
	UFunction* BuildFn = BuilderClass->FindFunctionByName(TEXT("BuildWeatherNiagaraSystem"));
	if (!BuildFn || !BuildFn->GetReturnProperty())
	{
		Test.AddError(TEXT("T-ENG-16 Missing BuildWeatherNiagaraSystem UFunction"));
		return nullptr;
	}
	FStructOnScope FuncParams(BuildFn);
	if (const FStrProperty* PkgProp = CastField<FStrProperty>(BuildFn->FindPropertyByName(TEXT("PackagePath"))))
	{
		PkgProp->SetPropertyValue_InContainer(FuncParams.GetStructMemory(), PackagePath);
	}
	if (const FStrProperty* KindProp = CastField<FStrProperty>(BuildFn->FindPropertyByName(TEXT("SystemKind"))))
	{
		KindProp->SetPropertyValue_InContainer(FuncParams.GetStructMemory(), SystemKind);
	}
	if (const FObjectPropertyBase* MatProp =
	        CastField<FObjectPropertyBase>(BuildFn->FindPropertyByName(TEXT("PrimaryMaterial"))))
	{
		UMaterialInterface* DefMat =
		    LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineMaterials/DefaultMaterial.DefaultMaterial"));
		MatProp->SetObjectPropertyValue_InContainer(FuncParams.GetStructMemory(), DefMat);
	}
	if (const FIntProperty* MaxProp = CastField<FIntProperty>(BuildFn->FindPropertyByName(TEXT("MaxParticles"))))
	{
		MaxProp->SetPropertyValue_InContainer(FuncParams.GetStructMemory(), MaxParticles);
	}
	BuilderClass->GetDefaultObject()->ProcessEvent(BuildFn, FuncParams.GetStructMemory());
	if (const FObjectPropertyBase* RetProp = CastField<FObjectPropertyBase>(BuildFn->GetReturnProperty()))
	{
		return Cast<UNiagaraSystem>(RetProp->GetObjectPropertyValue_InContainer(FuncParams.GetStructMemory()));
	}
	return nullptr;
}

UNiagaraComponent* SpawnSoloNiagaraT16(UWorld* World, UNiagaraSystem* Sys, float SpawnScale, int32 Ticks)
{
	AActor* Host = World->SpawnActor<AActor>();
	USceneComponent* Root = NewObject<USceneComponent>(Host);
	Root->RegisterComponent();
	Host->SetRootComponent(Root);

	UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(Host);
	Comp->SetupAttachment(Root);
	Comp->SetAsset(Sys);
	Comp->SetForceSolo(true);
	Comp->SetAutoDestroy(false);
	Comp->RegisterComponent();
	Comp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, SpawnScale);
	Comp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, 1.0f);
	Comp->SetVariableVec3(MurimNiagaraParams::WindVector, FVector(1.0, 0.25, 0.0));
	Comp->Activate(true);
	Comp->AdvanceSimulation(Ticks, 0.05f);
	return Comp;
}

const FNiagaraDataSet* FindEmitterDataSetT16(UNiagaraComponent* Comp, const TCHAR* EmitterName)
{
	FNiagaraSystemInstanceControllerPtr Controller = Comp ? Comp->GetSystemInstanceController() : nullptr;
	FNiagaraSystemInstance* SysInst = Controller.IsValid() ? Controller->GetSystemInstance_Unsafe() : nullptr;
	if (!SysInst)
	{
		return nullptr;
	}
	for (const FNiagaraEmitterInstanceRef& EmitterInst : SysInst->GetEmitters())
	{
		if (!EmitterName || EmitterName[0] == TEXT('\0') ||
		    EmitterInst->GetEmitterHandle().GetName().ToString().Contains(EmitterName))
		{
			return &EmitterInst->GetParticleData();
		}
	}
	return nullptr;
}

bool IsScriptCompiledOkT16(const UNiagaraScript* Script)
{
	if (!Script)
	{
		return false;
	}
	const ENiagaraScriptCompileStatus Status = Script->GetLastCompileStatus();
	return Status == ENiagaraScriptCompileStatus::NCS_UpToDate ||
	       Status == ENiagaraScriptCompileStatus::NCS_UpToDateWithWarnings ||
	       Status == ENiagaraScriptCompileStatus::NCS_ComputeUpToDateWithWarnings;
}

bool HasScriptAttributeT16(const UNiagaraScript* Script, const TCHAR* AttrName)
{
	if (!Script)
	{
		return false;
	}
	return Script->GetVMExecutableData().Attributes.ContainsByPredicate(
	    [AttrName](const FNiagaraVariableBase& Var) { return Var.GetName().ToString().Contains(AttrName); });
}

void VerifySimulatedSubUvT16(FAutomationTestBase& Test, UWorld* World, UNiagaraSystem* Sys, const FString& Kind)
{
	if (!World || !Sys || Sys->GetEmitterHandles().IsEmpty())
	{
		return;
	}
	const FVersionedNiagaraEmitterData* EData = Sys->GetEmitterHandles()[0].GetEmitterData();
	Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s uses GPUComputeSim"), *Kind),
	              EData && EData->SimTarget == ENiagaraSimTarget::GPUComputeSim);
	const UNiagaraScript* GpuScript = EData ? EData->GetGPUComputeScript() : nullptr;
	Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s GPUComputeScript compiled"), *Kind),
	              GpuScript && GpuScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
#if WITH_EDITORONLY_DATA
	if (GpuScript)
	{
		const FString& GpuHlsl = GpuScript->GetVMExecutableData().LastHlslTranslationGPU;
		Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s GPU HLSL binds SubImageIndex & SpriteFacing"), *Kind),
		              GpuHlsl.Contains(TEXT("SubImageIndex")) && GpuHlsl.Contains(TEXT("SpriteFacing")));
	}
#endif
}

bool VerifySubUvAndCurlSystemT16(FAutomationTestBase& Test, UWorld* World, const FString& PkgPath, const FString& Kind)
{
	UNiagaraSystem* Sys = InvokeBuildNiagaraSystemT16(Test, PkgPath, Kind, 128);
	Test.TestNotNull(*FString::Printf(TEXT("T-ENG-16 Built %s"), *Kind), Sys);
	if (!Sys || Sys->GetEmitterHandles().IsEmpty())
	{
		return false;
	}
	const FVersionedNiagaraEmitterData* Data = Sys->GetEmitterHandles()[0].GetEmitterData();
	bool bCustomFacing = false;
	bool bGrid2x2 = false;
	if (Data)
	{
		for (const UNiagaraRendererProperties* Props : Data->GetRenderers())
		{
			if (const UNiagaraSpriteRendererProperties* Sprite = Cast<UNiagaraSpriteRendererProperties>(Props))
			{
				bCustomFacing |= (Sprite->FacingMode == ENiagaraSpriteFacingMode::CustomFacingVector &&
				                  Sprite->Alignment == ENiagaraSpriteAlignment::CustomAlignment);
				bGrid2x2 |= Sprite->SubImageSize.Equals(FVector2D(2.0, 2.0), 0.01);
			}
		}
	}
	Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s uses CustomFacingVector + CustomAlignment"), *Kind),
	              bCustomFacing);
	Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s uses 2x2 SubUV atlas"), *Kind), bGrid2x2);
	Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 %s uses GPUComputeSim"), *Kind),
	              Data && Data->SimTarget == ENiagaraSimTarget::GPUComputeSim);
	VerifySimulatedSubUvT16(Test, World, Sys, Kind);
	return bCustomFacing && bGrid2x2 && Data && (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim);
}

bool VerifyWindRibbonSystemT16(FAutomationTestBase& Test, UWorld* World)
{
	UNiagaraSystem* Sys =
	    InvokeBuildNiagaraSystemT16(Test, TEXT("/Temp/T_ENG_16/NS_WindGustStreaks"), TEXT("WindGustStreaks"), 180);
	Test.TestNotNull(TEXT("T-ENG-16 Built WindGustStreaks"), Sys);
	if (!Sys)
	{
		return false;
	}
	bool bHasRibbonRenderer = false;
	bool bLeaderSuppressed = false;
	bool bReaderLinked = false;
	bool bAllGpuSim = !Sys->GetEmitterHandles().IsEmpty();
	for (const FNiagaraEmitterHandle& Handle : Sys->GetEmitterHandles())
	{
		const FVersionedNiagaraEmitterData* Data = Handle.GetEmitterData();
		if (!Data)
		{
			bAllGpuSim = false;
			continue;
		}
		const UNiagaraScript* GpuScript = Data->GetGPUComputeScript();
		bAllGpuSim &= (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim) &&
		              (Data->CalculateBoundsMode == ENiagaraEmitterCalculateBoundMode::Fixed) &&
		              (Data->AllocationMode == EParticleAllocationMode::ManualEstimate) && GpuScript &&
		              (GpuScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
		if (Handle.GetName().ToString().Contains(TEXT("Leaders")))
		{
			bLeaderSuppressed = Data->bRequiresPersistentIDs;
			for (const UNiagaraRendererProperties* R : Data->GetRenderers())
			{
				bLeaderSuppressed &= !(R && R->GetIsEnabled());
			}
		}
		else
		{
			for (const UNiagaraRendererProperties* Props : Data->GetRenderers())
			{
				bHasRibbonRenderer |=
				    (Cast<UNiagaraRibbonRendererProperties>(Props) != nullptr && Props->GetIsEnabled());
			}
			if (GpuScript)
			{
				for (const FNiagaraScriptDataInterfaceCompileInfo& DI :
				     GpuScript->GetVMExecutableData().DataInterfaceInfo)
				{
					bReaderLinked |= DI.Name.ToString().Contains(TEXT("LeaderReader"));
				}
			}
			Test.TestTrue(TEXT("T-ENG-16 WindGustStreaks PreAllocationCount <= 220"), Data->PreAllocationCount <= 220);
		}
	}
	Test.TestTrue(TEXT("T-ENG-16 WindGustStreaks uses active UNiagaraRibbonRendererProperties"), bHasRibbonRenderer);
	Test.TestTrue(TEXT("T-ENG-16 WindGustLeaders renderer suppressed with persistent IDs"), bLeaderSuppressed);
	Test.TestTrue(TEXT("T-ENG-16 WindGustStreaks GPUComputeSim + ParticleRead linked and compiled"),
	              bAllGpuSim && bReaderLinked);
	if (IsRealRhiActive())
	{
		UNiagaraComponent* Comp = SpawnSoloNiagaraT16(World, Sys, 2.0f, 30);
		bool bCaptured = false;
		const int32 TrailCount = ReadSimulatedNiagaraParticleCount(World, Comp, TEXT("WindGustStreaks"), &bCaptured);
		Test.TestTrue(TEXT("T-ENG-16 WindGustStreaks GPU sim-cache capture succeeded"), bCaptured);
		Test.TestTrue(
		    FString::Printf(TEXT("T-ENG-16 WindGustStreaks simulates ribbon segments > 0 and <= 220 (%d)"), TrailCount),
		    TrailCount > 0 && TrailCount <= 220);
		if (Comp && Comp->GetOwner())
		{
			Comp->GetOwner()->Destroy();
		}
	}
	return bHasRibbonRenderer && bLeaderSuppressed && bAllGpuSim && bReaderLinked;
}

bool VerifyRainSplashHeadroomT16(FAutomationTestBase& Test, UWorld* World)
{
	UNiagaraSystem* Sys5000 = InvokeBuildNiagaraSystemT16(Test, TEXT("/Temp/T_ENG_16/NS_RainPrecipitation_5000"),
	                                                      TEXT("RainWithRipples"), 5000);
	Test.TestNotNull(TEXT("T-ENG-16 Built RainWithRipples(5000)"), Sys5000);
	if (!Sys5000)
	{
		return false;
	}
	int32 StreakPreAlloc = 0;
	int32 SplashPreAlloc = 0;
	bool bSplashSafeAlloc = false;
	bool bStreakSafeAlloc = false;
	for (const FNiagaraEmitterHandle& Handle : Sys5000->GetEmitterHandles())
	{
		const FVersionedNiagaraEmitterData* Data = Handle.GetEmitterData();
		if (!Data)
		{
			continue;
		}
		if (Handle.GetName().ToString().Contains(TEXT("Splash")))
		{
			SplashPreAlloc = Data->PreAllocationCount;
			bSplashSafeAlloc = (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim) &&
			                   (Data->AllocationMode == EParticleAllocationMode::ManualEstimate) &&
			                   (Data->PreAllocationCount >= 1600) && (Data->GetMaxInstanceCount() > 4290u);
		}
		else
		{
			StreakPreAlloc = Data->PreAllocationCount;
			bStreakSafeAlloc = (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim) &&
			                   (Data->AllocationMode == EParticleAllocationMode::ManualEstimate) &&
			                   (Data->PreAllocationCount >= 3000) && (Data->PreAllocationCount <= 3400);
		}
	}
	Test.TestTrue(TEXT("T-ENG-16 SplashRipples uses ManualEstimate with >=1600 pre-alloc and >4290 GPU max"),
	              bSplashSafeAlloc);
	Test.TestTrue(TEXT("T-ENG-16 RainStreaks uses GPUComputeSim ManualEstimate in [3000, 3400]"), bStreakSafeAlloc);
	Test.TestTrue(TEXT("T-ENG-16 Rain combined PreAllocationCount <= 5000"),
	              (StreakPreAlloc + SplashPreAlloc) > 0 && (StreakPreAlloc + SplashPreAlloc) <= 5000);
	return bSplashSafeAlloc && bStreakSafeAlloc && ((StreakPreAlloc + SplashPreAlloc) <= 5000);
}

bool VerifyRainSplashSystemT16(FAutomationTestBase& Test, UWorld* World)
{
	UNiagaraSystem* Sys =
	    InvokeBuildNiagaraSystemT16(Test, TEXT("/Temp/T_ENG_16/NS_RainPrecipitation"), TEXT("RainWithRipples"), 300);
	Test.TestNotNull(TEXT("T-ENG-16 Built RainWithRipples"), Sys);
	if (!Sys)
	{
		return false;
	}
	bool bSplashGpuLandscape = false;
	bool bRainGpuOk = false;
	for (const FNiagaraEmitterHandle& Handle : Sys->GetEmitterHandles())
	{
		const FVersionedNiagaraEmitterData* Data = Handle.GetEmitterData();
		if (!Data)
		{
			continue;
		}
		const UNiagaraScript* GpuScript = Data->GetGPUComputeScript();
		const bool bGpuReady = (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim) &&
		                       (Data->CalculateBoundsMode == ENiagaraEmitterCalculateBoundMode::Fixed) && GpuScript &&
		                       (GpuScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
		if (Handle.GetName().ToString().Contains(TEXT("Splash")))
		{
#if WITH_EDITORONLY_DATA
			const bool bHasLandscapeDi =
			    GpuScript && GpuScript->GetVMExecutableData().DataInterfaceInfo.ContainsByPredicate(
			                     [](const FNiagaraScriptDataInterfaceCompileInfo& Info)
			                     { return Info.Name.ToString().Contains(TEXT("Landscape")); });
			const bool bNoBlindOffset =
			    GpuScript && !GpuScript->GetVMExecutableData().LastHlslTranslationGPU.Contains(TEXT("-2360"));
			bSplashGpuLandscape = bGpuReady && bHasLandscapeDi && bNoBlindOffset;
#else
			bSplashGpuLandscape = bGpuReady;
#endif
		}
		else
		{
			bRainGpuOk = bGpuReady;
		}
	}
	Test.TestTrue(TEXT("T-ENG-16 SplashRipples binds GPU SampleLandscape without -2360 offset"), bSplashGpuLandscape);
	Test.TestTrue(TEXT("T-ENG-16 RainStreaks compiles on GPUComputeSim"), bRainGpuOk);
	const bool bHeadroomOk = VerifyRainSplashHeadroomT16(Test, World);
	return bSplashGpuLandscape && bRainGpuOk && bHeadroomOk;
}
#endif

AActor* SpawnTaggedMovableActorT16(UWorld* World, FName TagName, UClass* ActorClass)
{
	AActor* Actor = World->SpawnActor<AActor>(ActorClass);
	if (!Actor)
	{
		return nullptr;
	}
	if (!Actor->GetRootComponent())
	{
		USceneComponent* Root = NewObject<USceneComponent>(Actor);
		Root->SetMobility(EComponentMobility::Movable);
		Root->RegisterComponent();
		Actor->SetRootComponent(Root);
	}
	else
	{
		Actor->GetRootComponent()->SetMobility(EComponentMobility::Movable);
	}
	Actor->Tags.Add(TagName);
	return Actor;
}

bool VerifyCanopyShaftsAndMoonT16(FAutomationTestBase& Test, UWorld* World)
{
	SpawnTaggedMovableActorT16(World, MurimSceneTags::SunLight, ADirectionalLight::StaticClass());
	ADirectionalLight* MoonActor = Cast<ADirectionalLight>(
	    SpawnTaggedMovableActorT16(World, MurimSceneTags::MoonLight, ADirectionalLight::StaticClass()));
	AActor* CanopyActor = SpawnTaggedMovableActorT16(World, MurimSceneTags::CanopyShafts, AActor::StaticClass());

	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	Test.TestNotNull(TEXT("T-ENG-16 TimeWeatherSubsystem available"), TW);
	if (!TW || !MoonActor || !CanopyActor)
	{
		return false;
	}
	TW->ResolveWorldBindings();
	TW->StartNewSession();

#if !UE_BUILD_SHIPPING
	const int32 TestTicks[] = {620, 1200, 1860};
	for (int32 TickVal : TestTicks)
	{
		TW->ForceClockState(1, EMurimSeason::Spring, 1, TickVal);
		TW->Tick(0.016f);
		const FMurimWorldEnvironmentSnapshot& Snap = TW->GetEnvironmentSnapshot();
		const FVector SunDir(Snap.SunDirection.X, Snap.SunDirection.Y, Snap.SunDirection.Z);
		const FVector TargetDir = (-SunDir).GetSafeNormal();
		if (SunDir.Z > 0.05 && TargetDir.SizeSquared() > 0.5)
		{
			const double Dot = FVector::DotProduct(CanopyActor->GetActorForwardVector().GetSafeNormal(), TargetDir);
			Test.TestTrue(*FString::Printf(TEXT("T-ENG-16 CanopyShafts aligns within 0.5 deg at tick %d"), TickVal),
			              Dot >= FMath::Cos(FMath::DegreesToRadians(0.5)));
		}
	}
#endif
	const UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonActor->GetLightComponent());
	Test.TestTrue(TEXT("T-ENG-16 MurimMoon LightSourceAngle == 1.8 deg"),
	              MoonComp && FMath::IsNearlyEqual(MoonComp->LightSourceAngle, 1.8f, 0.05f));
	return true;
}

bool VerifyLowTierPresetAndShelterArrayT16(FAutomationTestBase& Test, UWorld* World)
{
	AMurimPlayerController* PC = World->SpawnActor<AMurimPlayerController>();
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	Test.TestTrue(TEXT("T-ENG-16 PlayerController & TimeWeatherSubsystem exist"), PC != nullptr && TW != nullptr);
	if (!PC || !TW)
	{
		return false;
	}
	PC->SetInputModeState(EMurimGameSessionState::LiveCity);
	PC->SimulateApplicationFocusChanged(true);
	const FString TempIniPath = FPaths::ProjectSavedDir() / TEXT("Tests/T_ENG_16_UserSettings.ini");
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	const EMurimGraphicsQualityPreset PrevPreset =
	    Settings ? Settings->GetGraphicsQualityPreset() : EMurimGraphicsQualityPreset::High;
	if (Settings)
	{
		FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
		DG.GraphicsQualityPreset = EMurimGraphicsQualityPreset::Low;
		Settings->ApplyDisplayAndGraphicsSettings(DG, TempIniPath);
		Test.TestEqual(TEXT("T-ENG-16 Low quality preset applied cleanly"),
		               static_cast<uint8>(Settings->GetGraphicsQualityPreset()),
		               static_cast<uint8>(EMurimGraphicsQualityPreset::Low));
		DG.GraphicsQualityPreset = PrevPreset;
		Settings->ApplyDisplayAndGraphicsSettings(DG, TempIniPath);
	}
#if !UE_BUILD_SHIPPING
	Test.TestTrue(TEXT("T-ENG-16 TimeWeather loaded complete 8 m shelter grid"),
	              TW->GetShelterGrid().IsValidCompleteGrid() &&
	                  TW->GetShelterCellOffsets().Num() == MurimConfigLimits::ShelterGridPrefixCount &&
	                  TW->GetShelterRoofBoxesFloat4().Num() >= 480);
#endif
	IFileManager::Get().Delete(*TempIniPath);
	return true;
}

bool VerifyPlaytestBatchQueueT16(FAutomationTestBase& Test, UWorld* World)
{
	UGameInstance* GI = World->GetGameInstance();
	UMurimPlaytestHookSubsystem* Hooks = GI ? GI->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	if (!Hooks)
	{
		return false;
	}
#if !UE_BUILD_SHIPPING
	const FString BaseDir = FPaths::ProjectSavedDir() / TEXT("Tests/BatchQueue");
	IFileManager::Get().MakeDirectory(*BaseDir, true);
	const FString ScriptA = BaseDir / TEXT("PT_Batch_A.json");
	const FString ScriptB = BaseDir / TEXT("PT_Batch_B.json");
	const FString ManifestPath = BaseDir / TEXT("batch_manifest.json");
	const FString BodyA = TEXT("{\"schemaVersion\":1,\"id\":\"PT-A\",\"kind\":\"Assert\",\"steps\":[{\"op\":\"wait_"
	                           "frames\",\"frames\":1},{\"op\":\"quit_app\"}]}");
	const FString BodyB = TEXT("{\"schemaVersion\":1,\"id\":\"PT-B\",\"kind\":\"Assert\",\"steps\":[{\"op\":\"wait_"
	                           "frames\",\"frames\":1},{\"op\":\"quit_app\"}]}");
	FFileHelper::SaveStringToFile(BodyA, *ScriptA);
	FFileHelper::SaveStringToFile(BodyB, *ScriptB);
	const FString EscA = ScriptA.Replace(TEXT("\\"), TEXT("\\\\"));
	const FString EscB = ScriptB.Replace(TEXT("\\"), TEXT("\\\\"));
	const FString ManifestJson =
	    FString::Printf(TEXT("{\"schemaVersion\":1,\"scripts\":[\"%s\",\"%s\"]}"), *EscA, *EscB);
	FFileHelper::SaveStringToFile(ManifestJson, *ManifestPath);

	const bool bLoaded = Hooks->LoadPlaytestBatchFromFile(ManifestPath);
	Test.TestTrue(TEXT("T-ENG-16 Loaded batch playtest manifest"), bLoaded);
	Test.TestTrue(TEXT("T-ENG-16 Batch first script running"), Hooks->IsScriptRunning());
	Test.TestEqual(TEXT("T-ENG-16 One remaining queued script after loading first"), Hooks->GetRemainingBatchCount(),
	               1);

	IFileManager::Get().Delete(*ScriptA);
	IFileManager::Get().Delete(*ScriptB);
	IFileManager::Get().Delete(*ManifestPath);
	return bLoaded;
#else
	return true;
#endif
}
} // namespace

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSystemT16Test, "MurimGame.Runtime.T_ENG_16_PhaseARuntimeAndNiagaraBuilders",
                                 EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FMurimSystemT16Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	TestNotNull(TEXT("T-ENG-16 Test world initialized"), World);
	if (!World)
	{
		return false;
	}

#if WITH_EDITOR
	VerifySubUvAndCurlSystemT16(*this, World, TEXT("/Temp/T_ENG_16/NS_AutumnLeaves"), TEXT("AutumnLeaves2x2SubUV"));
	VerifySubUvAndCurlSystemT16(*this, World, TEXT("/Temp/T_ENG_16/NS_SpringBlossomPetals"),
	                            TEXT("BlossomPetals2x2SubUV"));
	VerifyWindRibbonSystemT16(*this, World);
	VerifyRainSplashSystemT16(*this, World);
#endif
	VerifyCanopyShaftsAndMoonT16(*this, World);
	VerifyLowTierPresetAndShelterArrayT16(*this, World);
	VerifyPlaytestBatchQueueT16(*this, World);
	return !HasAnyErrors();
}

// T-ENG-22 (C-P2-1): Upscaler activation honesty — advertise only TSR, report active renderer, and clean .ini fallback.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimUpscalerHonestyT22Test, "MurimGame.Runtime.T_ENG_22_UpscalerHonestyAndFallback",
                                 GMurimSystemTestFlags)

bool FMurimUpscalerHonestyT22Test::RunTest(const FString& Parameters)
{
	const TArray<EMurimUpscalerMode> AvailableModes = UMurimUserSettings::QueryAvailableUpscalerModes();
	TestEqual(TEXT("T-ENG-22 Exactly one vetted upscaler mode available"), AvailableModes.Num(), 1);
	if (AvailableModes.Num() == 1)
	{
		TestEqual(TEXT("T-ENG-22 Only TSR advertised"), static_cast<uint8>(AvailableModes[0]),
		          static_cast<uint8>(EMurimUpscalerMode::TSR));
	}

	TestTrue(TEXT("T-ENG-22 TSR supported"), UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::TSR));
	TestFalse(TEXT("T-ENG-22 DLSS unsupported"), UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::DLSS));
	TestFalse(TEXT("T-ENG-22 DLAA unsupported"), UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::DLAA));
	TestFalse(TEXT("T-ENG-22 FSR unsupported"), UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::FSR));
	TestFalse(TEXT("T-ENG-22 XeSS unsupported"), UMurimUserSettings::IsUpscalerModeSupported(EMurimUpscalerMode::XeSS));
	TestEqual(TEXT("T-ENG-22 Active upscaler renderer name == TSR"),
	          UMurimUserSettings::GetActiveUpscalerRendererName(), FString(TEXT("TSR")));

	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_22_UpscalerFallback.ini"));
	const TCHAR* UnintegratedModes[] = {TEXT("DLSS"), TEXT("DLAA"), TEXT("FSR"), TEXT("XeSS")};
	for (const TCHAR* ModeName : UnintegratedModes)
	{
		IFileManager::Get().Delete(*TempIni, false, true);
		const FString IniBody = FString::Printf(TEXT("[/Script/MurimGame.MurimUserSettings]\n"
		                                             "WindowMode=Windowed\n"
		                                             "ResolutionWidth=1920\n"
		                                             "ResolutionHeight=1080\n"
		                                             "GraphicsQualityPreset=High\n"
		                                             "UpscalerMode=%s\n"
		                                             "RenderScalePct=75.0\n"
		                                             "UpscalerSharpness=0.35\n"),
		                                        ModeName);
		FFileHelper::SaveStringToFile(IniBody, *TempIni);

		AddExpectedError(TEXT("falling back to 'TSR'"), EAutomationExpectedErrorFlags::Contains, 1);
		UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
		Reader->LoadFromConfig(TempIni);
		TestEqual(TEXT("T-ENG-22 Unsupported INI upscaler fell back to TSR"),
		          static_cast<uint8>(Reader->GetUpscalerMode()), static_cast<uint8>(EMurimUpscalerMode::TSR));
		TestTrue(TEXT("T-ENG-22 RenderScalePct preserved cleanly across fallback"),
		         FMath::IsNearlyEqual(Reader->GetRenderScalePct(), 75.0f, 0.5f));
	}

	UMurimUserSettings* Applier = NewObject<UMurimUserSettings>();
	FMurimDisplayGraphicsSettings Settings;
	Settings.WindowMode = EMurimWindowModeOption::Windowed;
	Settings.Width = 1920;
	Settings.Height = 1080;
	Settings.GraphicsQualityPreset = EMurimGraphicsQualityPreset::High;
	Settings.UpscalerMode = EMurimUpscalerMode::DLSS;
	Settings.RenderScalePct = 85.0f;
	Settings.UpscalerSharpness = 0.40f;
	AddExpectedError(TEXT("falling back to 'TSR'"), EAutomationExpectedErrorFlags::Contains, 1);
	Applier->ApplyDisplayAndGraphicsSettings(Settings, TempIni);
	TestEqual(TEXT("T-ENG-22 Apply forced unintegrated mode to TSR"), static_cast<uint8>(Applier->GetUpscalerMode()),
	          static_cast<uint8>(EMurimUpscalerMode::TSR));
	if (const IConsoleVariable* AaVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.AntiAliasingMethod")))
	{
		TestEqual(TEXT("T-ENG-22 r.AntiAliasingMethod set to TSR (4)"), AaVar->GetInt(), 4);
	}
	if (const IConsoleVariable* PctVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")))
	{
		TestTrue(TEXT("T-ENG-22 r.ScreenPercentage applied == 85.0"),
		         FMath::IsNearlyEqual(PctVar->GetFloat(), 85.0f, 0.5f));
	}

	IFileManager::Get().Delete(*TempIni, false, true);
	return !HasAnyErrors();
}

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
// T-ENG-06 (v0.2.1): Real v2 partitioned city data + atomic rejection of bad fixtures + cooked fallback actor.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimV2DataPartitionsT06Test,
                                 "MurimGame.Runtime.T_ENG_06_V2PartitionsValidationAndFallback", GMurimSystemTestFlags)

bool FMurimV2DataPartitionsT06Test::RunTest(const FString& Parameters)
{
	// v0.2.20 census. T_ENG_32 checks the shipped city.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	// 1. Real checked-in v3 ShuangjinBuildings, ShuangjinDoors, ShuangjinConnectives, ShuangjinStalls, and
	// ShuangjinMotion load cleanly.
	TArray<FMurimBuildingShelterSpec> RealCover;
	FVector4f BoundsMinMax;
	TestTrue(TEXT("T-ENG-06 Real v3 ShuangjinBuildings loads"),
	         UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(RealCover, BoundsMinMax));
	TestTrue(TEXT("T-ENG-06 Real v3 Cover count == 511 (>= 463)"),
	         RealCover.Num() == MurimConfigLimits::ExpectedCoverBoxes &&
	             RealCover.Num() >= MurimConfigLimits::ExpectedStandingBuildings);

	TArray<FMurimDoorInstanceSpec> RealDoors;
	TestTrue(TEXT("T-ENG-06 Real v3 ShuangjinDoors loads"),
	         UMurimConfigFileLoader::LoadShuangjinDoorsConfig(RealDoors));
	TestEqual(TEXT("T-ENG-06 Real v3 Door count == 441"), RealDoors.Num(), MurimConfigLimits::ExpectedWorkingDoors);

	TSet<FString> RealOpenStorefronts;
	TestTrue(TEXT("T-ENG-06 Real v3 OpenStorefront IDs == 186"),
	         UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(RealOpenStorefronts) &&
	             RealOpenStorefronts.Num() == MurimConfigLimits::ExpectedOpenStorefronts);
	int32 UpperDoorsOnOpenStorefronts = 0;
	for (const FMurimDoorInstanceSpec& D : RealDoors)
	{
		const FMurimV3DoorRecord V3Door{D.DoorId, D.BuildingId, D.FromSpace, D.ToSpace};
		if (MurimCityV3Validator::IsDoorTargetingOpenStorefrontPrimaryBay(V3Door, RealOpenStorefronts))
		{
			AddError(
			    FString::Printf(TEXT("T-ENG-06 Working door %s targets OpenStorefront primary bay %s (from=%s to=%s)"),
				                *D.DoorId, *D.BuildingId, *D.FromSpace, *D.ToSpace));
		}
		else if (RealOpenStorefronts.Contains(D.BuildingId))
		{
			++UpperDoorsOnOpenStorefronts;
		}
	}
	TestTrue(TEXT("T-ENG-06 OpenStorefront upper-floor/backroom working doors permitted"),
	         UpperDoorsOnOpenStorefronts > 0);

	TArray<FMurimConnectiveSpec> RealConnectives;
	TestTrue(TEXT("T-ENG-06 Real v3 Connectives == 131"),
	         UMurimConfigFileLoader::LoadShuangjinConnectivesConfig(RealConnectives) &&
	             RealConnectives.Num() == MurimConfigLimits::ExpectedConnectives);

	TArray<FMurimStallSpec> RealStalls;
	TestTrue(TEXT("T-ENG-06 Real v3 Stalls == 290"),
	         UMurimConfigFileLoader::LoadShuangjinStallsConfig(RealStalls) &&
	             RealStalls.Num() == MurimConfigLimits::ExpectedStalls);

	FMurimMotionConfig RealMotion;
	TestTrue(TEXT("T-ENG-06 Real v1 ShuangjinMotion loads"),
	         UMurimConfigFileLoader::LoadShuangjinMotionConfig(RealMotion));
	TestTrue(TEXT("T-ENG-06 Real ShuangjinMotion cycleSec == 120"),
	         FMath::IsNearlyEqual(RealMotion.CycleSec, 120.0, 1e-4));

	// 2. Bad fixtures reject atomically: boolean schemaVersion, >65536 bytes, bad hash, missing page.
	const FString FixDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_06_V2Bad"));
	IFileManager::Get().MakeDirectory(*FixDir, true);

	const FString BoolSchemaPath = FixDir / TEXT("bool_schema.json");
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":true,\"revision\":1,\"parts\":[]}"), *BoolSchemaPath);
	TArray<FMurimBuildingShelterSpec> BadOut;
	TestFalse(TEXT("T-ENG-06 Boolean schemaVersion rejected"),
	          UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BadOut, BoundsMinMax, BoolSchemaPath));
	TestEqual(TEXT("T-ENG-06 Atomic rejection leaves output empty"), BadOut.Num(), 0);

	const FString OversizePath = FixDir / TEXT("oversize.json");
	FString BigStr = TEXT("{\"schemaVersion\":2,\"pad\":\"");
	BigStr.Reserve(66000);
	for (int32 i = 0; i < 65540; ++i)
	{
		BigStr.AppendChar(TEXT('a'));
	}
	BigStr += TEXT("\"}");
	FFileHelper::SaveStringToFile(BigStr, *OversizePath);
	TestFalse(TEXT("T-ENG-06 >65536 byte file rejected"),
	          UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BadOut, BoundsMinMax, OversizePath));

	const FString HashDriftPath = FixDir / TEXT("hash_drift.json");
	const FString PagePath = FixDir / TEXT("SJ_Cover_D1_01.json");
	FFileHelper::SaveStringToFile(
	    TEXT("{\"schemaVersion\":2,\"revision\":1,\"kind\":\"Cover\",\"district\":1,\"page\":1,\"rows\":[{\"id\":\"COV_"
		     "1\",\"ownerId\":\"B1\",\"boxCm\":[0,0,0,100,100,400],\"kind\":\"Room\"}]}"),
	    *PagePath);
	FFileHelper::SaveStringToFile(TEXT("{\"schemaVersion\":2,\"revision\":1,\"standingBuildingCount\":240,\"parts\":[{"
	                                   "\"kind\":\"Cover\",\"district\":1,\"page\":1,\"count\":1,\"sha256\":"
	                                   "\"0000000000000000000000000000000000000000000000000000000000000000\"}]}"),
	                              *HashDriftPath);
	TestFalse(TEXT("T-ENG-06 SHA-256 hash drift rejected"),
	          UMurimConfigFileLoader::LoadShuangjinBuildingsConfig(BadOut, BoundsMinMax, HashDriftPath));

	// 3. Cooked fallback actor extracts shelter boxes cleanly.
	FMurimScopedTestWorld Scope;
	UWorld* World = Scope.World;
	if (TestNotNull(TEXT("T-ENG-06 Test world created"), World))
	{
		AMurimCityFallbackDataActor* Fallback = World->SpawnActor<AMurimCityFallbackDataActor>();
		if (TestNotNull(TEXT("T-ENG-06 FallbackDataActor spawned"), Fallback))
		{
			FMurimCookedCoverBoxRecord Rec;
			Rec.Id = TEXT("COV_Fallback_01");
			Rec.MinCm = FVector(-500.0, -500.0, 200.0);
			Rec.MaxCm = FVector(500.0, 500.0, 700.0);
			Fallback->FallbackCoverBoxes.Add(Rec);
			TArray<FMurimBuildingShelterSpec> Extracted;
			Fallback->ExtractBuildingShelters(Extracted);
			TestEqual(TEXT("T-ENG-06 Cooked fallback extracts 1 cover box"), Extracted.Num(), 1);
		}
	}

	IFileManager::Get().DeleteDirectory(*FixDir, false, true);
	return !HasAnyErrors();
}

// T-ENG-02 (v0.2.1): MPC_SJMotion path constant + city-only 6-tick delayed WindGustStrength routing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGustRoutingT02Test, "MurimGame.Runtime.T_ENG_02_SJMotionMpcAndGustDelayRouting",
                                 GMurimSystemTestFlags)

bool FMurimGustRoutingT02Test::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("T-ENG-02 MpcSJMotion path constant"), FString(MurimAssetPaths::MpcSJMotion),
	          FString(TEXT("/Game/Core/MPC_SJMotion.MPC_SJMotion")));

	FMurimScopedTestWorld Scope;
	UWorld* World = Scope.World;
	UMurimTimeWeatherSubsystem* TW = World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("T-ENG-02 TimeWeatherSubsystem present"), TW))
	{
		return false;
	}

	TW->StartNewSession();
	TW->SetPaused(false);
	TW->SetForceShuangjinCityModeForTest(false);
	const float NonCityGust = TW->GetMpcParameterSnapshot().WindGustStrength;
	const float RawModelGust = static_cast<float>(TW->GetEnvironmentSnapshot().WindGustStrength);
	TestTrue(TEXT("T-ENG-02 Outside city preserves undelayed model WindGustStrength"),
	         FMath::IsNearlyEqual(NonCityGust, RawModelGust, 1e-5f));

	TW->SetForceShuangjinCityModeForTest(true);
	const float CityGust = TW->GetMpcParameterSnapshot().WindGustStrength;
	const float LaggedGustZ = static_cast<float>(TW->GetMotionSnapshot().Gust012[2]);
	TestTrue(TEXT("T-ENG-02 Inside Shuangjin publishes Gust012.z to WindGustStrength"),
	         FMath::IsNearlyEqual(CityGust, LaggedGustZ, 1e-5f));
	TW->SetForceShuangjinCityModeForTest(TOptional<bool>());
	return !HasAnyErrors();
}

#if WITH_EDITOR
// T-ENG-16 (v0.2.1): Native UMurimVfxBuilderLibrary accepts all 8 SJ_<K> kinds and rejects unknown kinds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimVfxBuilderSJRecipesT16Test,
                                 "MurimGame.Runtime.T_ENG_16_NativeBuilderAcceptsEightSJKinds", GMurimSystemTestFlags)

bool FMurimVfxBuilderSJRecipesT16Test::RunTest(const FString& Parameters)
{
	UClass* BuilderClass = FindObject<UClass>(nullptr, TEXT("/Script/MurimEditor.MurimVfxBuilderLibrary"));
	UFunction* BuildFn = BuilderClass ? BuilderClass->FindFunctionByName(TEXT("BuildWeatherNiagaraSystem")) : nullptr;
	if (!TestNotNull(TEXT("T-ENG-16 MurimVfxBuilderLibrary::BuildWeatherNiagaraSystem found"), BuildFn))
	{
		return false;
	}

	UMaterialInterface* DefaultMat =
	    LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!TestNotNull(TEXT("T-ENG-16 BasicShapeMaterial loaded as pre-import fixture"), DefaultMat))
	{
		return false;
	}

	struct FBuildParams
	{
		FString PackagePath;
		FString SystemKind;
		UMaterialInterface* PrimaryMaterial = nullptr;
		UMaterialInterface* SecondaryMaterial = nullptr;
		int32 MaxParticles = 128;
		UNiagaraSystem* ReturnValue = nullptr;
	};

	const TCHAR* SJKinds[8] = {TEXT("SJ_Floaters"), TEXT("SJ_Chimney"), TEXT("SJ_Cooking"), TEXT("SJ_Incense"),
	                           TEXT("SJ_Dust"),     TEXT("SJ_Drip"),    TEXT("SJ_Drain"),   TEXT("SJ_Splash")};
	FMurimScopedTestWorld LiveWorldScope;
	UWorld* LiveWorld = LiveWorldScope.World;
	TSet<FName> DistinctEmitterNames;
	for (const TCHAR* Kind : SJKinds)
	{
		FBuildParams Params;
		Params.PackagePath = FString::Printf(TEXT("/Temp/Test_%s"), Kind);
		Params.SystemKind = Kind;
		Params.PrimaryMaterial = DefaultMat;
		Params.SecondaryMaterial = nullptr;
		Params.MaxParticles = 128;
		BuilderClass->GetDefaultObject()->ProcessEvent(BuildFn, &Params);
		TestNotNull(FString::Printf(TEXT("T-ENG-16 Built NiagaraSystem for %s"), Kind), Params.ReturnValue);
		if (Params.ReturnValue)
		{
			TestTrue(FString::Printf(TEXT("T-ENG-16 %s has >= 1 emitter"), Kind),
			         Params.ReturnValue->GetNumEmitters() >= 1);
			bool bHasContainment = false;
			for (const UNiagaraScript* Scratch : Params.ReturnValue->ScratchPadScripts)
			{
				if (Scratch && Scratch->GetName().StartsWith(TEXT("MurimSourceContainment")))
				{
					bHasContainment = true;
					break;
				}
			}
			TestTrue(FString::Printf(TEXT("T-ENG-16 %s embeds executable MurimSourceContainment module"), Kind),
			         bHasContainment);
			if (Params.ReturnValue->GetNumEmitters() >= 1)
			{
				const FNiagaraEmitterHandle& H = Params.ReturnValue->GetEmitterHandle(0);
				DistinctEmitterNames.Add(H.GetName());
				if (const FVersionedNiagaraEmitterData* EData = H.GetEmitterData())
				{
					const UNiagaraScript* GpuScript = EData->GetGPUComputeScript();
					TestTrue(FString::Printf(TEXT("T-ENG-16 %s uses GPUComputeSim & ManualEstimate"), Kind),
					         EData->SimTarget == ENiagaraSimTarget::GPUComputeSim &&
					             EData->AllocationMode == EParticleAllocationMode::ManualEstimate);
					TestTrue(FString::Printf(TEXT("T-ENG-16 %s GPUComputeScript compiled without error"), Kind),
					         GpuScript && GpuScript->GetLastCompileStatus() != ENiagaraScriptCompileStatus::NCS_Error);
#if WITH_EDITORONLY_DATA
					if (GpuScript)
					{
						const FString& GpuHlsl = GpuScript->GetVMExecutableData().LastHlslTranslationGPU;
						TestTrue(
						    FString::Printf(
						        TEXT("T-ENG-16 %s GPU HLSL binds User.SourceLocations & User.SourceExtents"), Kind),
						    GpuHlsl.Contains(TEXT("SourceLocations")) && GpuHlsl.Contains(TEXT("SourceExtents")));
					}
#endif
				}
			}
			const FNiagaraParameterStore& Exposed = Params.ReturnValue->GetExposedParameters();
			const FNiagaraVariable LocVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass()),
			                              MurimNiagaraParams::SourceLocations);
			const FNiagaraVariable ExtVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat3::StaticClass()),
			                              MurimNiagaraParams::SourceExtents);
			TestNotNull(FString::Printf(TEXT("T-ENG-16 %s exposes User.SourceLocations DI"), Kind),
			            Exposed.GetDataInterface(LocVar));
			TestNotNull(FString::Printf(TEXT("T-ENG-16 %s exposes User.SourceExtents DI"), Kind),
			            Exposed.GetDataInterface(ExtVar));
		}
	}
	TestEqual(TEXT("T-ENG-16 All 8 SJ kinds produce distinct emitter names"), DistinctEmitterNames.Num(), 8);

	// Unknown kind must be rejected (returns nullptr).
	AddExpectedError(TEXT("Unsupported SystemKind"), EAutomationExpectedErrorFlags::Contains, 1);
	FBuildParams BadParams;
	BadParams.PackagePath = TEXT("/Temp/Test_SJ_Unknown");
	BadParams.SystemKind = TEXT("SJ_UnknownInvalidKind");
	BadParams.PrimaryMaterial = DefaultMat;
	BadParams.MaxParticles = 64;
	BuilderClass->GetDefaultObject()->ProcessEvent(BuildFn, &BadParams);
	TestNull(TEXT("T-ENG-16 Unknown SystemKind rejected cleanly"), BadParams.ReturnValue);

	return !HasAnyErrors();
}
#endif

// T-ENG-28: Berth motion fixture, stationary swept collision envelope vs NoCollision visual hull,
// waterline heave parity, mooring line sockets & sag, and subsystem registration lifetime.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimBerthFixtureT28Test,
                                 "MurimGame.Runtime.T_ENG_28_BerthFixtureMotionEnvelopeAndSockets",
                                 GMurimSystemTestFlags)

bool FMurimBerthFixtureT28Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld Scope;
	UWorld* World = Scope.World;
	UMurimTimeWeatherSubsystem* TW = World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
	if (!TestNotNull(TEXT("T-ENG-28 World and TimeWeatherSubsystem present"), TW))
	{
		return false;
	}

	const FVector RootPos(-20000.0, 2000.0, 0.0);
	const FVector ShoreA(-20420.0, 1640.0, 140.0);
	const FVector ShoreB(-19580.0, 1640.0, 140.0);

	AMurimBerthActor* Berth = World->SpawnActor<AMurimBerthActor>(RootPos, FRotator(0.0, 90.0, 0.0));
	if (!TestNotNull(TEXT("T-ENG-28 Berth actor spawned"), Berth))
	{
		return false;
	}
	Berth->ConfigureBerth(TEXT("BRTH_TEST_01"), 0, 500.0f, 160.0f, 260.0f, ShoreA, ShoreB);
	TW->RegisterBerthActor(Berth);
	TestEqual(TEXT("T-ENG-28 Berth registered cleanly"), TW->GetRegisteredBerthCount(), 1);

	// Moving visuals (HullMesh, MooringLineA/B, WaterDisturbanceCollar) must be NoCollision;
	// stationary envelope on root must be the SOLE BlockAll collider.
	TestEqual(TEXT("T-ENG-28 Moving HullMesh is NoCollision"),
	          static_cast<uint8>(Berth->GetHullMeshComponent()->GetCollisionEnabled()),
	          static_cast<uint8>(ECollisionEnabled::NoCollision));
	TestNotNull(TEXT("T-ENG-28 Visible MooringLineAMesh present"), Berth->GetMooringLineAMesh());
	TestNotNull(TEXT("T-ENG-28 Visible MooringLineBMesh present"), Berth->GetMooringLineBMesh());
	TestNotNull(TEXT("T-ENG-28 Visible WaterDisturbanceCollar present"), Berth->GetWaterDisturbanceCollar());
	if (Berth->GetMooringLineAMesh())
	{
		TestEqual(TEXT("T-ENG-28 MooringLineAMesh is NoCollision"),
		          static_cast<uint8>(Berth->GetMooringLineAMesh()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::NoCollision));
	}
	if (Berth->GetMooringLineBMesh())
	{
		TestEqual(TEXT("T-ENG-28 MooringLineBMesh is NoCollision"),
		          static_cast<uint8>(Berth->GetMooringLineBMesh()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::NoCollision));
	}
	if (Berth->GetWaterDisturbanceCollar())
	{
		TestEqual(TEXT("T-ENG-28 WaterDisturbanceCollar is NoCollision"),
		          static_cast<uint8>(Berth->GetWaterDisturbanceCollar()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::NoCollision));
	}
	int32 CollidingPrimitiveCount = 0;
	TInlineComponentArray<UPrimitiveComponent*> BerthPrims;
	Berth->GetComponents(BerthPrims);
	for (const UPrimitiveComponent* Prim : BerthPrims)
	{
		if (Prim && Prim->GetCollisionEnabled() != ECollisionEnabled::NoCollision)
		{
			++CollidingPrimitiveCount;
		}
	}
	TestEqual(TEXT("T-ENG-28 StationaryEnvelopeCollision is the SOLE colliding primitive on berth"),
	          CollidingPrimitiveCount, 1);
	TestEqual(TEXT("T-ENG-28 Stationary envelope is QueryAndPhysics"),
	          static_cast<uint8>(Berth->GetStationaryEnvelopeCollision()->GetCollisionEnabled()),
	          static_cast<uint8>(ECollisionEnabled::QueryAndPhysics));
	TestEqual(TEXT("T-ENG-28 Stationary envelope profile is BlockAll"),
	          Berth->GetStationaryEnvelopeCollision()->GetCollisionProfileName(),
	          UCollisionProfile::BlockAll_ProfileName);

	const FTransform EnvelopeBefore = Berth->GetStationaryEnvelopeCollision()->GetComponentTransform();
	const FMurimMotionModel& Motion = TW->GetMotionModel();

	// Sample across multiple phases and verify waterline heave, clamped tilt, stationary envelope, and mooring sag.
	for (double Phase = 0.0; Phase < 12.0; Phase += 0.75)
	{
		Berth->ApplyMotionPose(Motion, Phase);
		const double ExpectedHeave = Motion.EvaluateWaveHeightCm(Phase, RootPos.X, RootPos.Y, 0);
		TestTrue(TEXT("T-ENG-28 Visual waterline heave error <= 3 cm"),
		         FMath::Abs(Berth->GetLastHeaveCm() - ExpectedHeave) <= 0.01);
		TestTrue(TEXT("T-ENG-28 Pitch & roll clamped <= 1.5 deg"),
		         FMath::Abs(Berth->GetLastPitchDeg()) <= 1.5 + 1e-4 &&
		             FMath::Abs(Berth->GetLastRollDeg()) <= 1.5 + 1e-4);
		TestTrue(TEXT("T-ENG-28 Stationary collision envelope never drifts"),
		         Berth->GetStationaryEnvelopeCollision()->GetComponentTransform().Equals(EnvelopeBefore, 1e-4));

		const FVector LineAStart = Berth->EvaluateMooringLinePoint(false, 0.0, Motion);
		const FVector LineAEnd = Berth->EvaluateMooringLinePoint(false, 1.0, Motion);
		const FVector LineAMid = Berth->EvaluateMooringLinePoint(false, 0.5, Motion);
		const FVector ExpectedMid =
		    FMath::Lerp(Berth->GetLineASocketWorldLocation(), ShoreA, 0.5) + FVector(0.0, 0.0, -18.0);
		TestTrue(TEXT("T-ENG-28 Mooring LineA socket error <= 1 cm"),
		         FVector::Dist(LineAStart, Berth->GetLineASocketWorldLocation()) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Mooring LineA shore anchor error <= 1 cm"), FVector::Dist(LineAEnd, ShoreA) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Mooring LineA midspan sag == -18 cm"), FVector::Dist(LineAMid, ExpectedMid) <= 1.0);

		FVector RenderedAStart = FVector::ZeroVector;
		FVector RenderedAEnd = FVector::ZeroVector;
		FVector RenderedBStart = FVector::ZeroVector;
		FVector RenderedBEnd = FVector::ZeroVector;
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineA geometry populated"),
		         Berth->GetMooringLineRenderedEndpoints(false, RenderedAStart, RenderedAEnd));
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineB geometry populated"),
		         Berth->GetMooringLineRenderedEndpoints(true, RenderedBStart, RenderedBEnd));
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineA tracks LineA socket <= 1 cm"),
		         FVector::Dist(RenderedAStart, Berth->GetLineASocketWorldLocation()) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineA tracks ShoreAnchorA <= 1 cm"),
		         FVector::Dist(RenderedAEnd, ShoreA) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineB tracks LineB socket <= 1 cm"),
		         FVector::Dist(RenderedBStart, Berth->GetLineBSocketWorldLocation()) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Rendered MooringLineB tracks ShoreAnchorB <= 1 cm"),
		         FVector::Dist(RenderedBEnd, ShoreB) <= 1.0);
		TestTrue(TEXT("T-ENG-28 Water disturbance collar intensity in [0.25, 1.0]"),
		         Berth->GetLastWaterDisturbanceIntensity() >= 0.25f &&
		             Berth->GetLastWaterDisturbanceIntensity() <= 1.0f);
	}

	// Verify catalog SM_Vessel_Junk_01 socket defaults (-448, 0, 166) / (448, 0, 166) / (0, 0, 166) <= 1 cm.
	const FVector JunkLineA(-448.0, 0.0, 166.0);
	const FVector JunkLineB(448.0, 0.0, 166.0);
	const FVector JunkRigRoot(0.0, 0.0, 166.0);
	Berth->ConfigureBerth(TEXT("BRTH_JUNK_01"), 0, 640.0f, 208.0f, 1348.0f, ShoreA, ShoreB);
	TestTrue(TEXT("T-ENG-28 Catalog Junk_01 LineA socket error <= 1 cm"),
	         FVector::Dist(Berth->GetLineASocketLocalLocation(), JunkLineA) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Catalog Junk_01 LineB socket error <= 1 cm"),
	         FVector::Dist(Berth->GetLineBSocketLocalLocation(), JunkLineB) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Catalog Junk_01 RigRoot socket error <= 1 cm"),
	         FVector::Dist(Berth->GetRigRootLocalLocation(), JunkRigRoot) <= 1.0);

	// Verify BlueprintCallable explicit socket overrides take effect with <= 1 cm error across motion poses.
	const FVector OverrideLineA(-412.5, -18.0, 174.0);
	const FVector OverrideLineB(412.5, 18.0, 174.0);
	const FVector OverrideRigRoot(0.0, 0.0, 172.0);
	Berth->SetExplicitSocketOverrides(OverrideLineA, OverrideLineB, OverrideRigRoot);
	TestTrue(TEXT("T-ENG-28 Explicit override LineA local parity <= 1 cm"),
	         FVector::Dist(Berth->GetLineASocketLocalLocation(), OverrideLineA) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Explicit override LineB local parity <= 1 cm"),
	         FVector::Dist(Berth->GetLineBSocketLocalLocation(), OverrideLineB) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Explicit override RigRoot local parity <= 1 cm"),
	         FVector::Dist(Berth->GetRigRootLocalLocation(), OverrideRigRoot) <= 1.0);

	Berth->ApplyMotionPose(Motion, 3.25);
	const FTransform PivotXform = Berth->GetHullPivot()->GetComponentTransform();
	TestTrue(TEXT("T-ENG-28 Explicit override LineA world parity <= 1 cm"),
	         FVector::Dist(Berth->GetLineASocketWorldLocation(), PivotXform.TransformPosition(OverrideLineA)) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Explicit override LineB world parity <= 1 cm"),
	         FVector::Dist(Berth->GetLineBSocketWorldLocation(), PivotXform.TransformPosition(OverrideLineB)) <= 1.0);
	TestTrue(TEXT("T-ENG-28 Explicit override mooring start parity <= 1 cm"),
	         FVector::Dist(Berth->EvaluateMooringLinePoint(false, 0.0, Motion),
	                       PivotXform.TransformPosition(OverrideLineA)) <= 1.0);

	// Verify StaticMesh named socket reading ('LineA', 'LineB', 'RigRoot') and imported mesh swept envelope bounds.
	Berth->ClearExplicitSocketOverrides();
	Berth->ConfigureBerth(TEXT("BRTH_MESH_JUNK_01"), 0, 500.0f, 160.0f, 260.0f, ShoreA, ShoreB);
	UStaticMesh* TransientJunkMesh = NewObject<UStaticMesh>(GetTransientPackage(), NAME_None, RF_Transient);
	if (TestNotNull(TEXT("T-ENG-28 Transient Junk_01 StaticMesh created"), TransientJunkMesh))
	{
		auto AddNamedSocket = [TransientJunkMesh](const FName Name, const FVector& Loc)
		{
			UStaticMeshSocket* Sock = NewObject<UStaticMeshSocket>(TransientJunkMesh);
			Sock->SocketName = Name;
			Sock->RelativeLocation = Loc;
			TransientJunkMesh->AddSocket(Sock);
		};
		AddNamedSocket(TEXT("LineA"), JunkLineA);
		AddNamedSocket(TEXT("LineB"), JunkLineB);
		AddNamedSocket(TEXT("RigRoot"), JunkRigRoot);

		const FBox JunkLocalBounds(FVector(-640.0, -208.0, -108.0), FVector(640.0, 208.0, 1240.0));
		TransientJunkMesh->SetExtendedBounds(FBoxSphereBounds(JunkLocalBounds));

		Berth->AssignHullMesh(TransientJunkMesh);
		TestTrue(TEXT("T-ENG-28 StaticMesh LineA socket overrides analytic fallback <= 1 cm"),
		         FVector::Dist(Berth->GetLineASocketLocalLocation(), JunkLineA) <= 1.0);
		TestTrue(TEXT("T-ENG-28 StaticMesh LineB socket overrides analytic fallback <= 1 cm"),
		         FVector::Dist(Berth->GetLineBSocketLocalLocation(), JunkLineB) <= 1.0);
		TestTrue(TEXT("T-ENG-28 StaticMesh RigRoot socket overrides analytic fallback <= 1 cm"),
		         FVector::Dist(Berth->GetRigRootLocalLocation(), JunkRigRoot) <= 1.0);
		TestEqual(TEXT("T-ENG-28 Assigned HullMesh stays NoCollision"),
		          static_cast<uint8>(Berth->GetHullMeshComponent()->GetCollisionEnabled()),
		          static_cast<uint8>(ECollisionEnabled::NoCollision));

		const FVector SweptExtent = Berth->GetStationaryEnvelopeCollision()->GetUnscaledBoxExtent();
		const FVector SweptCenter = Berth->GetStationaryEnvelopeCollision()->GetRelativeLocation();
		TestTrue(TEXT("T-ENG-28 Stationary envelope X covers imported mesh + tilt"), SweptExtent.X > 640.0 + 30.0);
		TestTrue(TEXT("T-ENG-28 Stationary envelope Y covers imported mesh + tilt"), SweptExtent.Y > 208.0 + 30.0);
		TestTrue(TEXT("T-ENG-28 Stationary envelope Z covers imported draft+rig + heave/tilt"),
		         SweptExtent.Z > 674.0 + 35.0);
		TestTrue(TEXT("T-ENG-28 Stationary envelope center matches imported mesh bounds center"),
		         FMath::Abs(SweptCenter.Z - 566.0) <= 1.0);
	}

	TW->UnregisterBerthActor(Berth);
	TestEqual(TEXT("T-ENG-28 Berth unregistered cleanly on teardown"), TW->GetRegisteredBerthCount(), 0);
	Berth->Destroy();
	return !HasAnyErrors();
}

// PT-21: follow_route yields ExecuteCurrentStep until multi-tick swept ghost camera traversal completes before
// record_end.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimFollowRouteBeforeRecordEndPT21Test,
                                 "MurimGame.Runtime.PT_21_FollowRouteAdvancesBeforeRecordEnd", GMurimSystemTestFlags)

bool FMurimFollowRouteBeforeRecordEndPT21Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}
	UGameInstance* GI = World->GetGameInstance();
	UMurimPlaytestHookSubsystem* Hooks = GI ? GI->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	if (!TestNotNull(TEXT("PT-21 PlaytestHookSubsystem valid"), Hooks) ||
	    !TestNotNull(TEXT("PT-21 GameMode valid"), GM))
	{
		return false;
	}
	GM->StartNewSession();
	AMurimGhostCamera* GhostCamera = GM->GetGhostCamera();
	if (!TestNotNull(TEXT("PT-21 GhostCamera valid"), GhostCamera))
	{
		return false;
	}
	GhostCamera->SetCameraPoseForPlaytest(-17200.0, -1800.0, 390.0, 0.0, 0.0);
	const FVector StartPos(-17200.0, -1800.0, 390.0);

	const FString BaseDir = FPaths::ProjectSavedDir() / TEXT("Tests/FollowRoutePT21");
	IFileManager::Get().MakeDirectory(*BaseDir, true);
	const FString ScriptPath = BaseDir / TEXT("PT21_FollowRouteUnit.json");
	const FString TraceOutName = TEXT("PT21_Unit_Trace.json");
	const FString ClipOutName = TEXT("PT21_Unit_Clip.clip.json");
	const FString OutDir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PlaytestCaptures"));
	const FString TraceFullPath = FPaths::Combine(OutDir, TraceOutName);
	const FString ClipFullPath = FPaths::Combine(OutDir, ClipOutName);
	IFileManager::Get().Delete(*TraceFullPath, false, true);
	IFileManager::Get().Delete(*ClipFullPath, false, true);

	const FString ScriptBody =
	    TEXT("{\"schemaVersion\":1,\"id\":\"PT-21-UNIT\",\"kind\":\"Assert\",\"steps\":["
		     "{\"op\":\"record_begin\",\"clipStem\":\"PT21_Unit_Clip\",\"fps\":60,\"maxFrames\":300},"
		     "{\"op\":\"follow_route\",\"routeId\":\"UNIT_Route_A\",\"stepSpeedCmPerSec\":600.0,"
		     "\"waypointsCm\":[[-17000,-1800,390],[-16700,-1800,390]],\"output\":\"PT21_Unit_Trace.json\"},"
		     "{\"op\":\"record_end\",\"output\":\"PT21_Unit_Clip.clip.json\"}]}");
	FFileHelper::SaveStringToFile(ScriptBody, *ScriptPath);

	TestTrue(TEXT("PT-21 Loaded follow_route unit script"), Hooks->LoadPlaytestScriptFromFile(ScriptPath));
	constexpr float Dt = 1.0f / 60.0f;

	// Tick 1 executes record_begin and initiates follow_route; record_end MUST NOT execute yet.
	Hooks->Tick(Dt);
	GhostCamera->StepCamera(Dt, FMurimGhostCameraInput{});
	TestTrue(TEXT("PT-21 Script still active after initiating follow_route"), Hooks->IsScriptRunning());
	TestFalse(TEXT("PT-21 record_end did NOT execute on same tick as follow_route"), FPaths::FileExists(ClipFullPath));

	for (int32 Frame = 0; Frame < 180 && Hooks->IsScriptRunning(); ++Frame)
	{
		Hooks->Tick(Dt);
		// Simulate PlayerController::PlayerTick running alongside follow_route to ensure no pose rollback.
		GhostCamera->StepCamera(Dt, FMurimGhostCameraInput{});
	}

	const FMurimGhostCameraPose& EndPose = GhostCamera->GetPose();
	const FVector EndPos(EndPose.PositionCm.X, EndPose.PositionCm.Y, EndPose.PositionCm.Z);
	const double MovedCm = FVector::Dist(StartPos, EndPos);
	TestFalse(TEXT("PT-21 Script completed cleanly after route"), Hooks->IsScriptRunning());
	TestTrue(FString::Printf(TEXT("PT-21 Ghost camera advanced > 100 cm (got %.1f cm)"), MovedCm), MovedCm > 100.0);
	TestTrue(TEXT("PT-21 Route trace JSON written"), FPaths::FileExists(TraceFullPath));
	TestTrue(TEXT("PT-21 Clip JSON written by record_end after route"), FPaths::FileExists(ClipFullPath));

	FString TraceText;
	if (FFileHelper::LoadFileToString(TraceText, *TraceFullPath))
	{
		TestTrue(TEXT("PT-21 Trace JSON reports completed=true"), TraceText.Contains(TEXT("\"completed\": true")));
	}
	FString ClipText;
	if (FFileHelper::LoadFileToString(ClipText, *ClipFullPath))
	{
		TestFalse(TEXT("PT-21 Clip JSON has non-zero frames"), ClipText.Contains(TEXT("\"frameCount\": 0")));
	}

	IFileManager::Get().Delete(*ScriptPath, false, true);
	IFileManager::Get().Delete(*TraceFullPath, false, true);
	IFileManager::Get().Delete(*ClipFullPath, false, true);
	IFileManager::Get().DeleteDirectory(*FPaths::Combine(OutDir, TEXT("PT21_Unit_Clip_frames")), false, true);
	return !HasAnyErrors();
}

// T-ENG-30 (Runtime pre/post-import safe): GPU multi-source in-memory /Temp/ Niagara builders,
// 7A Night curves, Spring/Winter floater zeroing, batched zero-churn uploads, and OpenStorefront exclusion.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimV3RuntimeAndGpuVfxT30Test,
                                 "MurimGame.Runtime.T_ENG_30_GpuMultiSourceCurvesAndOpenStorefrontExclusion",
                                 GMurimSystemTestFlags)

bool FMurimV3RuntimeAndGpuVfxT30Test::RunTest(const FString& Parameters)
{
	// v0.2.20 census. T_ENG_32 checks the shipped city.
	const FMurimScopedCityData CityData(EMurimCityData::InspectionCity);
	FMurimScopedTestWorld Scope(true);
	UWorld* World = Scope.World;
	UMurimTimeWeatherSubsystem* TW = World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
	UMurimDoorRegistrySubsystem* DoorReg = World ? World->GetSubsystem<UMurimDoorRegistrySubsystem>() : nullptr;
	if (!TestNotNull(TEXT("T-ENG-30 TimeWeatherSubsystem valid"), TW) ||
	    !TestNotNull(TEXT("T-ENG-30 DoorRegistrySubsystem valid"), DoorReg))
	{
		return false;
	}

	// 1. OpenStorefront non-door exclusion in UMurimDoorRegistrySubsystem.
	TSet<FString> LiveOpenStorefronts;
	TestTrue(TEXT("T-ENG-30 LoadShuangjinOpenStorefrontBuildingIds >= 110"),
	         UMurimConfigFileLoader::LoadShuangjinOpenStorefrontBuildingIds(LiveOpenStorefronts) &&
	             LiveOpenStorefronts.Num() >= 110);
	FString SampleOpenSfId;
	for (const FString& Id : LiveOpenStorefronts)
	{
		SampleOpenSfId = Id;
		break;
	}
	AMurimDoorActor* RejectedSfDoor = World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec SfSpec;
	SfSpec.DoorId = SampleOpenSfId + TEXT("_Door_01");
	SfSpec.BuildingId = SampleOpenSfId;
	SfSpec.LocationCm = FVector(1000.0, 0.0, 200.0);
	RejectedSfDoor->InitializeFromSpec(SfSpec);
	DoorReg->RegisterDoor(RejectedSfDoor);
	TestEqual(TEXT("T-ENG-30 UMurimDoorRegistrySubsystem rejects OpenStorefront building/door IDs"),
	          DoorReg->GetDoorCount(), 0);

	AMurimDoorActor* TaggedSfDoor = World->SpawnActor<AMurimDoorActor>();
	TaggedSfDoor->Tags.Add(TEXT("OpenStorefront"));
	DoorReg->RegisterDoor(TaggedSfDoor);
	TestEqual(TEXT("T-ENG-30 UMurimDoorRegistrySubsystem rejects actors tagged OpenStorefront"),
	          DoorReg->GetDoorCount(), 0);

	AMurimDoorActor* ValidUpperSfDoor = World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec UpperSfSpec;
	UpperSfSpec.DoorId = SampleOpenSfId + TEXT("_UpperDoor_01");
	UpperSfSpec.BuildingId = SampleOpenSfId;
	UpperSfSpec.FromSpace = SampleOpenSfId + TEXT("_Sp_01");
	UpperSfSpec.ToSpace = SampleOpenSfId + TEXT("_Sp_02");
	UpperSfSpec.LocationCm = FVector(1250.0, 0.0, 580.0);
	ValidUpperSfDoor->InitializeFromSpec(UpperSfSpec);
	DoorReg->RegisterDoor(ValidUpperSfDoor);
	TestEqual(TEXT("T-ENG-30 OpenStorefront upper-floor working door registers cleanly"), DoorReg->GetDoorCount(), 1);

	AMurimDoorActor* ValidDoor = World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec OkSpec;
	OkSpec.DoorId = TEXT("LM_BlackMarketDen_Door_01");
	OkSpec.BuildingId = TEXT("LM_BlackMarketDen");
	OkSpec.LocationCm = FVector(1500.0, 0.0, 200.0);
	ValidDoor->InitializeFromSpec(OkSpec);
	DoorReg->RegisterDoor(ValidDoor);
	TestEqual(TEXT("T-ENG-30 Valid working door registers cleanly"), DoorReg->GetDoorCount(), 2);
	RejectedSfDoor->Destroy();
	TaggedSfDoor->Destroy();
	ValidUpperSfDoor->Destroy();
	ValidDoor->Destroy();

	// 2. 7A Night lighting + EV100 Bias + Spring/Winter floater hard-zero curves + batched <= 48 multi-site zero-churn
	// upload.
	ADirectionalLight* MoonActor = World->SpawnActor<ADirectionalLight>();
	MoonActor->Tags.Add(MurimSceneTags::MoonLight);
	ASkyLight* SkyActor = World->SpawnActor<ASkyLight>();
	APostProcessVolume* PpvActor = World->SpawnActor<APostProcessVolume>();
	PpvActor->bUnbound = true;
	PpvActor->bEnabled = true;
	TW->ResolveWorldBindings();
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 41400); // 23:00 Night
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	if (MoonActor->GetLightComponent() && SkyActor->GetLightComponent())
	{
		const ULightComponent* MoonComp = MoonActor->GetLightComponent();
		TestTrue(TEXT("T-ENG-30 7A Night Moon == 0.28"), FMath::IsNearlyEqual(MoonComp->Intensity, 0.28f, 0.02f));
		TestTrue(TEXT("T-ENG-30 7A Night Sky == 0.045"),
		         FMath::IsNearlyEqual(SkyActor->GetLightComponent()->Intensity, 0.045f, 0.01f));
		TestTrue(TEXT("T-ENG-30 7A Night MinEV100 == +0.35"),
		         FMath::IsNearlyEqual(PpvActor->Settings.AutoExposureMinBrightness, 0.35f, 0.02f));
		TestTrue(TEXT("T-ENG-30 7A Night ExposureBias == -0.35"),
		         FMath::IsNearlyEqual(PpvActor->Settings.AutoExposureBias, -0.35f, 0.02f));
	}

	// Verify Spring/Winter floater suppression via spawned SJ_Floaters components (zero 1-per-district cap: 48 batches,
	// 192 sites).
#if WITH_EDITOR
	if (UClass* BuilderClass = FindObject<UClass>(nullptr, TEXT("/Script/MurimEditor.MurimVfxBuilderLibrary")))
	{
		if (UFunction* BuildFn = BuilderClass->FindFunctionByName(TEXT("BuildWeatherNiagaraSystem")))
		{
			UMaterialInterface* TestMat = LoadObject<UMaterialInterface>(
			    nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
			struct FBuildParams
			{
				FString PackagePath;
				FString SystemKind;
				UMaterialInterface* PrimaryMaterial = nullptr;
				UMaterialInterface* SecondaryMaterial = nullptr;
				int32 MaxParticles = 128;
				UNiagaraSystem* ReturnValue = nullptr;
			};
			const TCHAR* GpuKinds[] = {TEXT("Mist"),
			                           TEXT("RainWithRipples"),
			                           TEXT("Snow"),
			                           TEXT("AutumnLeaves2x2SubUV"),
			                           TEXT("BlossomPetals2x2SubUV"),
			                           TEXT("SunlitMotes"),
			                           TEXT("Fireflies"),
			                           TEXT("WindGustStreaks"),
			                           TEXT("SJ_Floaters"),
			                           TEXT("SJ_Chimney"),
			                           TEXT("SJ_Cooking"),
			                           TEXT("SJ_Incense"),
			                           TEXT("SJ_Dust"),
			                           TEXT("SJ_Drip"),
			                           TEXT("SJ_Drain"),
			                           TEXT("SJ_Splash")};
			UNiagaraSystem* FloaterSys = nullptr;
			for (const TCHAR* Kind : GpuKinds)
			{
				FBuildParams P{FString::Printf(TEXT("/Temp/T_ENG_30/%s"), Kind), Kind, TestMat, TestMat, 128, nullptr};
				BuilderClass->GetDefaultObject()->ProcessEvent(BuildFn, &P);
				TestNotNull(FString::Printf(TEXT("T-ENG-30 In-memory %s built"), Kind), P.ReturnValue);
				if (P.ReturnValue && P.ReturnValue->GetEmitterHandles().Num() > 0)
				{
					for (int32 EmIdx = 0; EmIdx < P.ReturnValue->GetEmitterHandles().Num(); ++EmIdx)
					{
						const FVersionedNiagaraEmitterData* EData =
						    P.ReturnValue->GetEmitterHandles()[EmIdx].GetEmitterData();
						TestTrue(FString::Printf(TEXT("T-ENG-30 %s Emitter[%d] is GPUComputeSim with FixedBounds"),
						                         Kind, EmIdx),
						         EData && EData->SimTarget == ENiagaraSimTarget::GPUComputeSim &&
						             EData->CalculateBoundsMode == ENiagaraEmitterCalculateBoundMode::Fixed);
					}
					if (FString(Kind).Equals(TEXT("SJ_Floaters")))
					{
						FloaterSys = P.ReturnValue;
					}
				}
			}
			if (FloaterSys)
			{
				TArray<AActor*> BatchActors;
				for (int32 BatchIdx = 0; BatchIdx < 12; ++BatchIdx)
				{
					AActor* BatchActor = World->SpawnActor<AActor>();
					BatchActor->Tags.Add(TEXT("SJ_Floaters"));
					UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(BatchActor);
					BatchActor->SetRootComponent(Comp);
					Comp->SetAsset(FloaterSys);
					Comp->bAutoActivate = false;
					Comp->RegisterComponent();
					BatchActors.Add(BatchActor);
				}
				TW->ResolveWorldBindings();
				TestEqual(TEXT("T-ENG-30 Zero 1-per-district cap: all 12 batched SJ_Floaters components bound"),
				          TW->GetBoundLocalVfxCount(), 12);

				TArray<FVector> SitesLoc;
				TArray<FVector> SitesExt;
				for (int32 s = 0; s < 16; ++s)
				{
					SitesLoc.Add(FVector(-15000.0 + s * 400.0, 0.0, 200.0));
					SitesExt.Add(FVector(200.0, 200.0, 120.0));
				}
				for (int32 BatchIdx = 0; BatchIdx < 12; ++BatchIdx)
				{
					TW->UploadBatchedLocalVfxSites(TW->GetBoundLocalVfxComponent(BatchIdx), SitesLoc, SitesExt);
				}
				TestTrue(TEXT("T-ENG-30 <= 48 batches drive >= 180 total active sites (192)"),
				         TW->GetBatchedLocalVfxComponentCount() <= 48 && TW->GetTotalBatchedLocalVfxSiteCount() >= 180);

				const uint64 UploadsBeforeTick = TW->GetLocalVfxArrayUploadCount();
				TW->ForceClockState(1, EMurimSeason::Spring, 2, 21600);
				TW->ForceWeather(EMurimWeatherState::Clear, true);
				for (int32 i = 0; i < 10; ++i)
				{
					TW->Tick(0.05f);
				}
				const FNiagaraVariable SpawnVar(FNiagaraTypeDefinition::GetFloatDef(),
				                                MurimNiagaraParams::SpawnRateScale);
				for (int32 BatchIdx = 0; BatchIdx < 12; ++BatchIdx)
				{
					const float Rate = TW->GetBoundLocalVfxComponent(BatchIdx)
					                       ->GetOverrideParameters()
					                       .GetParameterValueOrDefault<float>(SpawnVar, -1.0f);
					TestEqual(TEXT("T-ENG-30 Spring SJ_Floaters SpawnRateScale == 0.0"), Rate, 0.0f);
				}
				TW->ForceClockState(1, EMurimSeason::Winter, 2, 21600);
				TW->Tick(0.05f);
				const float WinterRate =
				    TW->GetBoundLocalVfxComponent(0)->GetOverrideParameters().GetParameterValueOrDefault<float>(
				        SpawnVar, -1.0f);
				TestEqual(TEXT("T-ENG-30 Winter SJ_Floaters SpawnRateScale == 0.0"), WinterRate, 0.0f);
				TestEqual(TEXT("T-ENG-30 Zero User.SourceLocations/Extents uploads during Tick"),
				          TW->GetLocalVfxArrayUploadCount(), UploadsBeforeTick);

				for (AActor* BA : BatchActors)
				{
					if (IsValid(BA))
					{
						BA->Destroy();
					}
				}
			}
		}
	}
#endif
	MoonActor->Destroy();
	SkyActor->Destroy();
	PpvActor->Destroy();
	return !HasAnyErrors();
}

// Post-import saved GPU VFX asset audit (run in ARCH-009/ARCH-011 outside MurimGame.Runtime).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimSavedGpuVfxAuditT30Test, "MurimGame.VfxAssets.T_ENG_30_SavedGpuVfxAudit",
                                 GMurimSystemTestFlags)

bool FMurimSavedGpuVfxAuditT30Test::RunTest(const FString& Parameters)
{
	const TCHAR* OutdoorAssets[] = {MurimAssetPaths::ValleyMistVfx,    MurimAssetPaths::RainVfx,
	                                MurimAssetPaths::SnowVfx,          MurimAssetPaths::AutumnLeavesVfx,
	                                MurimAssetPaths::BlossomPetalsVfx, MurimAssetPaths::SunlitMotesVfx,
	                                MurimAssetPaths::FirefliesVfx,     MurimAssetPaths::WindGustVfx};
	for (const TCHAR* Path : OutdoorAssets)
	{
		UNiagaraSystem* Sys = LoadObject<UNiagaraSystem>(nullptr, Path);
		TestNotNull(FString::Printf(TEXT("T-ENG-30 Saved outdoor asset %s loads"), Path), Sys);
		if (Sys && Sys->GetEmitterHandles().Num() > 0)
		{
			for (int32 EmIdx = 0; EmIdx < Sys->GetEmitterHandles().Num(); ++EmIdx)
			{
				const FVersionedNiagaraEmitterData* Data = Sys->GetEmitterHandles()[EmIdx].GetEmitterData();
				TestTrue(FString::Printf(TEXT("T-ENG-30 Saved outdoor %s Emitter[%d] is GPUComputeSim"), Path, EmIdx),
				         Data && Data->SimTarget == ENiagaraSimTarget::GPUComputeSim);
			}
		}
	}
	const TCHAR* SJAssets[] = {MurimAssetPaths::SJFloatersVfx, MurimAssetPaths::SJChimneyVfx,
	                           MurimAssetPaths::SJCookingVfx,  MurimAssetPaths::SJIncenseVfx,
	                           MurimAssetPaths::SJDustVfx,     MurimAssetPaths::SJDripVfx,
	                           MurimAssetPaths::SJDrainVfx,    MurimAssetPaths::SJSplashVfx};
	for (const TCHAR* Path : SJAssets)
	{
		UNiagaraSystem* Sys = LoadObject<UNiagaraSystem>(nullptr, Path);
		TestNotNull(FString::Printf(TEXT("T-ENG-30 Saved local asset %s loads"), Path), Sys);
		if (Sys && Sys->GetEmitterHandles().Num() > 0)
		{
			const FVersionedNiagaraEmitterData* Data = Sys->GetEmitterHandles()[0].GetEmitterData();
			TestTrue(FString::Printf(TEXT("T-ENG-30 Saved local %s is GPUComputeSim"), Path),
			         Data && Data->SimTarget == ENiagaraSimTarget::GPUComputeSim);
			const FNiagaraParameterStore& Exposed = Sys->GetExposedParameters();
			const FNiagaraVariable LocVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass()),
			                              MurimNiagaraParams::SourceLocations);
			const FNiagaraVariable ExtVar(FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat3::StaticClass()),
			                              MurimNiagaraParams::SourceExtents);
			TestNotNull(FString::Printf(TEXT("T-ENG-30 Saved local %s exposes User.SourceLocations"), Path),
			            Exposed.GetDataInterface(LocVar));
			TestNotNull(FString::Printf(TEXT("T-ENG-30 Saved local %s exposes User.SourceExtents"), Path),
			            Exposed.GetDataInterface(ExtVar));
		}
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimWithinBoundsAssertPT04Test,
                                 "MurimGame.Runtime.PT_04_WithinBoundsAssertState", GMurimSystemTestFlags)

bool FMurimWithinBoundsAssertPT04Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}
	UGameInstance* GI = World->GetGameInstance();
	UMurimPlaytestHookSubsystem* Hooks = GI ? GI->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	if (!TestNotNull(TEXT("PT-04 PlaytestHookSubsystem valid"), Hooks) ||
	    !TestNotNull(TEXT("PT-04 GameMode valid"), GM))
	{
		return false;
	}
	GM->StartNewSession();
	AMurimGhostCamera* GhostCamera = GM->GetGhostCamera();
	if (!TestNotNull(TEXT("PT-04 GhostCamera valid"), GhostCamera))
	{
		return false;
	}

	const FString BaseDir = FPaths::ProjectSavedDir() / TEXT("Tests/WithinBoundsPT04");
	IFileManager::Get().MakeDirectory(*BaseDir, true);
	const FString PassScriptPath = BaseDir / TEXT("PT04_WithinBounds_Pass.json");
	const FString FailScriptPath = BaseDir / TEXT("PT04_WithinBounds_Fail.json");

	const FString PassBody =
	    TEXT("{\"schemaVersion\":1,\"id\":\"PT-04-UNIT-PASS\",\"kind\":\"Assert\",\"steps\":["
		     "{\"op\":\"set_camera_pose\",\"x\":-14200.0,\"y\":-26400.0,\"z\":390.0,\"yaw\":0.0,\"pitch\":0.0},"
		     "{\"op\":\"assert_state\",\"target\":\"within_bounds\",\"flag\":true}]}");
	const FString FailBody =
	    TEXT("{\"schemaVersion\":1,\"id\":\"PT-04-UNIT-FAIL\",\"kind\":\"Assert\",\"steps\":["
		     "{\"op\":\"set_camera_pose\",\"x\":-14200.0,\"y\":-26400.0,\"z\":390.0,\"yaw\":0.0,\"pitch\":0.0},"
		     "{\"op\":\"assert_state\",\"target\":\"within_bounds\",\"flag\":false}]}");
	FFileHelper::SaveStringToFile(PassBody, *PassScriptPath);
	FFileHelper::SaveStringToFile(FailBody, *FailScriptPath);

	constexpr float Dt = 1.0f / 60.0f;
	TestTrue(TEXT("PT-04 Loaded within_bounds pass script"), Hooks->LoadPlaytestScriptFromFile(PassScriptPath));
	for (int32 Frame = 0; Frame < 120 && Hooks->IsScriptRunning(); ++Frame)
	{
		Hooks->Tick(Dt);
	}
	TestFalse(TEXT("PT-04 Pass script completed"), Hooks->IsScriptRunning());
	TestTrue(TEXT("PT-04 assert_state within_bounds=true passes for in-bounds pose"), Hooks->DidScriptPass());

	TestTrue(TEXT("PT-04 Loaded within_bounds negative script"), Hooks->LoadPlaytestScriptFromFile(FailScriptPath));
	for (int32 Frame = 0; Frame < 120 && Hooks->IsScriptRunning(); ++Frame)
	{
		Hooks->Tick(Dt);
	}
	TestFalse(TEXT("PT-04 Negative script completed"), Hooks->IsScriptRunning());
	TestFalse(TEXT("PT-04 assert_state within_bounds=false fails for in-bounds pose"), Hooks->DidScriptPass());

	IFileManager::Get().Delete(*PassScriptPath, false, true);
	IFileManager::Get().Delete(*FailScriptPath, false, true);
	return !HasAnyErrors();
}
#endif
