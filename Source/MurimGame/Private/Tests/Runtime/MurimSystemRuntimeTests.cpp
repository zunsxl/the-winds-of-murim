#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/GameInstance.h"
#include "Engine/SkyLight.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"
#include "NiagaraComponent.h"
#include "NiagaraParameterStore.h"
#include "NiagaraTypes.h"
#include "Settings/MurimUserSettings.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

namespace
{
	constexpr EAutomationTestFlags GMurimSystemTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;
}

// T-ENG-02: UMurimTimeWeatherSubsystem MPC parameter snapshot matches MurimCore within 1e-4 and freezes when paused.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimTimeWeatherMpcT02Test,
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
	TestTrue(TEXT("T-ENG-02 TimeOfDay01"), FMath::IsNearlyEqual(Mpc.TimeOfDay01, static_cast<float>(Ref.TimeOfDay01), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonIndex"), FMath::IsNearlyEqual(Mpc.SeasonIndex, static_cast<float>(Ref.SeasonIndex), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonProgress"), FMath::IsNearlyEqual(Mpc.SeasonProgress, static_cast<float>(Ref.SeasonProgress), 1e-4f));
	TestTrue(TEXT("T-ENG-02 Wetness"), FMath::IsNearlyEqual(Mpc.Wetness, static_cast<float>(Ref.Wetness), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SnowCover"), FMath::IsNearlyEqual(Mpc.SnowCover, static_cast<float>(Ref.SnowCover), 1e-4f));
	TestTrue(TEXT("T-ENG-02 FrostLevel"), FMath::IsNearlyEqual(Mpc.FrostLevel, static_cast<float>(Ref.FrostLevel), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MistDensity"), FMath::IsNearlyEqual(Mpc.MistDensity, static_cast<float>(Ref.MistDensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 CloudCoverage"), FMath::IsNearlyEqual(Mpc.CloudCoverage, static_cast<float>(Ref.CloudCoverage), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindStrength"), FMath::IsNearlyEqual(Mpc.WindStrength, static_cast<float>(Ref.WindStrength), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindTime"), FMath::IsNearlyEqual(Mpc.WindTime, static_cast<float>(Ref.WindTime), 1e-4f));
	TestTrue(TEXT("T-ENG-02 DeciduousBareness"), FMath::IsNearlyEqual(Mpc.DeciduousBareness, static_cast<float>(Ref.DeciduousBareness), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SpringBlossomWeight"), FMath::IsNearlyEqual(Mpc.SpringBlossomWeight, static_cast<float>(Ref.SpringBlossomWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 RainIntensity"), FMath::IsNearlyEqual(Mpc.RainIntensity, static_cast<float>(Ref.RainIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SnowIntensity"), FMath::IsNearlyEqual(Mpc.SnowIntensity, static_cast<float>(Ref.SnowIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 AutumnLeafFallActive"), FMath::IsNearlyEqual(Mpc.AutumnLeafFallActive, static_cast<float>(Ref.AutumnLeafFallActive), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SimulationPaused == 0"), FMath::IsNearlyEqual(Mpc.SimulationPaused, 0.0f, 1e-4f));
	TestTrue(TEXT("T-ENG-02 PuddleFill"), FMath::IsNearlyEqual(Mpc.PuddleFill, static_cast<float>(Ref.PuddleFill), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MorningMistWeight"), FMath::IsNearlyEqual(Mpc.MorningMistWeight, static_cast<float>(Ref.MorningMistWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunbeamIntensity"), FMath::IsNearlyEqual(Mpc.SunbeamIntensity, static_cast<float>(Ref.SunbeamIntensity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WarmFloraActivity"), FMath::IsNearlyEqual(Mpc.WarmFloraActivity, static_cast<float>(Ref.WarmFloraActivity), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WarmFloraYellowing"), FMath::IsNearlyEqual(Mpc.WarmFloraYellowing, static_cast<float>(Ref.WarmFloraYellowing), 1e-4f));
	TestTrue(TEXT("T-ENG-02 BlossomPetalWeight"), FMath::IsNearlyEqual(Mpc.BlossomPetalWeight, static_cast<float>(Ref.BlossomPetalWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunlitMoteWeight"), FMath::IsNearlyEqual(Mpc.SunlitMoteWeight, static_cast<float>(Ref.SunlitMoteWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 FireflyWeight"), FMath::IsNearlyEqual(Mpc.FireflyWeight, static_cast<float>(Ref.FireflyWeight), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindGustStrength"), FMath::IsNearlyEqual(Mpc.WindGustStrength, static_cast<float>(Ref.WindGustStrength), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SunDirection.Z"), FMath::IsNearlyEqual(Mpc.SunDirection.B, static_cast<float>(Ref.SunDirection.Z), 1e-4f));
	TestTrue(TEXT("T-ENG-02 MoonDirection.Z"), FMath::IsNearlyEqual(Mpc.MoonDirection.B, static_cast<float>(Ref.MoonDirection.Z), 1e-4f));
	TestTrue(TEXT("T-ENG-02 WindDirection.X"), FMath::IsNearlyEqual(Mpc.WindDirection.R, static_cast<float>(Ref.WindDirection.X), 1e-4f));
	TestTrue(TEXT("T-ENG-02 SeasonalFoliageTint.R"), FMath::IsNearlyEqual(Mpc.SeasonalFoliageTint.R, Ref.SeasonalFoliageTint.R, 1e-4f));

	TW->SetPaused(true);
	const float FrozenWindTime = TW->GetMpcParameterSnapshot().WindTime;
	const float FrozenTimeOfDay = TW->GetMpcParameterSnapshot().TimeOfDay01;
	for (int32 Frame = 0; Frame < 100; ++Frame)
	{
		TW->Tick(0.05f);
	}
	TestEqual(TEXT("T-ENG-02 SimulationPaused == 1"), TW->GetMpcParameterSnapshot().SimulationPaused, 1.0f);
	TestEqual(TEXT("T-ENG-02 WindTime frozen on pause"), TW->GetMpcParameterSnapshot().WindTime, FrozenWindTime);
	TestEqual(TEXT("T-ENG-02 TimeOfDay01 frozen on pause"), TW->GetMpcParameterSnapshot().TimeOfDay01, FrozenTimeOfDay);

#if !UE_BUILD_SHIPPING
	// §2.3 Warm-Key / Cool-Fill Lighting & Niagara Freeze verification
	FActorSpawnParameters LightSpawn;
	LightSpawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ADirectionalLight* SunActor = World->SpawnActor<ADirectionalLight>(ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	SunActor->Tags.Add(MurimSceneTags::SunLight);
	if (ULightComponent* SunLightComp = SunActor->GetLightComponent())
	{
		SunLightComp->SetMobility(EComponentMobility::Movable);
	}
	ADirectionalLight* MoonActor = World->SpawnActor<ADirectionalLight>(ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	MoonActor->Tags.Add(MurimSceneTags::MoonLight);
	if (ULightComponent* MoonLightComp = MoonActor->GetLightComponent())
	{
		MoonLightComp->SetMobility(EComponentMobility::Movable);
	}
	ASkyLight* SkyActor = World->SpawnActor<ASkyLight>(ASkyLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	if (USkyLightComponent* SkyLightComp = SkyActor->GetLightComponent())
	{
		SkyLightComp->SetMobility(EComponentMobility::Movable);
	}
	AExponentialHeightFog* FogActor = World->SpawnActor<AExponentialHeightFog>(AExponentialHeightFog::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	FogActor->Tags.Add(MurimSceneTags::HeightFog);
	AActor* RainActor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, LightSpawn);
	RainActor->Tags.Add(MurimSceneTags::RainVfx);
	UNiagaraComponent* RainComp = NewObject<UNiagaraComponent>(RainActor, TEXT("RainTestComp"));
	RainComp->SetForceSolo(true);
	RainComp->bAutoActivate = false;
	RainComp->RegisterComponent();
	RainActor->SetRootComponent(RainComp);

	TW->ResolveWorldBindings();
	TW->SetPaused(false);
	TW->ForceWeather(EMurimWeatherState::Clear, true);

	// Day phase (1200 ticks = noon)
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 1200);
	const UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent());
	const UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonActor->GetLightComponent());
	const USkyLightComponent* SkyComp = SkyActor->GetLightComponent();
	const UExponentialHeightFogComponent* FogComp = FogActor->GetComponent();
	TestNotNull(TEXT("T-ENG-02 SunComp valid"), SunComp);
	TestNotNull(TEXT("T-ENG-02 MoonComp valid"), MoonComp);
	TestNotNull(TEXT("T-ENG-02 SkyComp valid"), SkyComp);
	TestNotNull(TEXT("T-ENG-02 FogComp valid"), FogComp);
	if (SunComp && SkyComp && FogComp)
	{
		TestTrue(TEXT("T-ENG-02 Clear Day Sun intensity >= 4.0"), SunComp->Intensity >= 4.0f);
		TestTrue(TEXT("T-ENG-02 Clear Day Sky cool fill intensity >= 1.0"), SkyComp->Intensity >= 1.0f);
		TestTrue(TEXT("T-ENG-02 Clear Day Sky cool tint (B > R)"), SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Fog StartDistance >= 18000 cm"), FogComp->StartDistance >= 18000.0f - 1.0f);
		TestTrue(TEXT("T-ENG-02 Fog MaxOpacity <= 0.56"), FogComp->FogMaxOpacity <= 0.56f + 1e-3f);
	}

	// Dawn min sun elevation >= 15 deg
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 600);
	const double SunZUp = -SunActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-02 Dawn Sun elevation >= 15 deg"), SunZUp >= FMath::Sin(FMath::DegreesToRadians(15.0)) - 1e-2);

	// Night min moon elevation >= 25 deg, sun off/below horizon, no SkyAtmosphere scattering on MoonLight, and dark indigo SkyLight/Fog
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 2300);
	const double MoonZUp = -MoonActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-02 Night Moon elevation >= 25 deg"), MoonZUp >= FMath::Sin(FMath::DegreesToRadians(25.0)) - 1e-2);
	TestTrue(TEXT("T-ENG-02 Night Sun dropped below horizon (Pitch >= +12 deg)"), SunActor->GetActorForwardVector().Z >= FMath::Sin(FMath::DegreesToRadians(12.0)) - 1e-2);
	if (SunComp && MoonComp && SkyComp && FogComp)
	{
		TestEqual(TEXT("T-ENG-02 Night Sun intensity == 0.0"), SunComp->Intensity, 0.0f);
		TestFalse(TEXT("T-ENG-02 Night Sun invisible"), SunComp->IsVisible());
		TestFalse(TEXT("T-ENG-02 Night Sun AtmosphereSunLight disabled"), static_cast<bool>(SunComp->bAtmosphereSunLight));
		TestFalse(TEXT("T-ENG-02 Night Moon AtmosphereSunLight always disabled"), static_cast<bool>(MoonComp->bAtmosphereSunLight));
		TestTrue(TEXT("T-ENG-02 Night Moon intensity in [1.35, 1.55]"), MoonComp->Intensity >= 1.35f && MoonComp->Intensity <= 1.55f);
		TestTrue(TEXT("T-ENG-02 Night Sky fill intensity in [0.18, 0.28]"), SkyComp->Intensity >= 0.18f && SkyComp->Intensity <= 0.28f);
		TestTrue(TEXT("T-ENG-02 Night Sky cool indigo tint (B > R)"), SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Night Fog dark indigo-navy (B > R, R <= 0.10)"), FogComp->FogInscatteringLuminance.B > FogComp->FogInscatteringLuminance.R && FogComp->FogInscatteringLuminance.R <= 0.10f);
	}

	// Winter Snow cool-white lighting immediately on ForceWeather(Snow, true) (VR-P2-01)
	TW->ForceClockState(1, EMurimSeason::Winter, 3, 1100);
	TW->ForceWeather(EMurimWeatherState::Snow, true);
	TestTrue(TEXT("T-ENG-02 Winter Snow saturates SnowCover == 1.0 immediately"),
		FMath::IsNearlyEqual(TW->GetMpcParameterSnapshot().SnowCover, 1.0f, 1e-4f));
	if (SunComp && SkyComp)
	{
		TestTrue(TEXT("T-ENG-02 Snow Day Sun cool-white (B >= R)"), SunComp->GetLightColor().B >= SunComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 Snow Day Sky cool-white (B > R)"), SkyComp->GetLightColor().B > SkyComp->GetLightColor().R);
	}

	// Immediate Winter -> Spring jump while paused must snap SnowCover & FrostLevel cleanly to 0 (VR2-P0-01)
	TW->SetPaused(true);
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 200);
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
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 1100);
	TW->ForceWeather(EMurimWeatherState::OvercastMist, true);
	if (SunComp && SkyComp && FogComp)
	{
		TestTrue(TEXT("T-ENG-02 OvercastMist Sun softened to overcast range [1.35, 1.65]"),
			SunComp->Intensity >= 1.35f && SunComp->Intensity <= 1.65f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Sun cool diffused tint (B > R)"),
			SunComp->GetLightColor().B > SunComp->GetLightColor().R);
		TestTrue(TEXT("T-ENG-02 OvercastMist SkyLight cool fill lifted [1.50, 1.60]"),
			SkyComp->Intensity >= 1.50f - 1e-3f && SkyComp->Intensity <= 1.60f + 1e-3f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog StartDistance in [13000, 15000] cm"),
			FogComp->StartDistance >= 13000.0f - 1.0f && FogComp->StartDistance <= 15000.0f + 1.0f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog density ~2.5-3.5x Clear Day"),
			FogComp->FogDensity >= 0.0028f * 2.5f && FogComp->FogDensity <= 0.0028f * 3.6f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog MaxOpacity <= 0.56 (EC-11)"),
			FogComp->FogMaxOpacity <= 0.56f + 1e-3f);
		TestTrue(TEXT("T-ENG-02 OvercastMist Fog cool blue-silver inscattering (B > R)"),
			FogComp->FogInscatteringLuminance.B > FogComp->FogInscatteringLuminance.R);
	}

	// Niagara pause freeze and unpause
	TW->ForceClockState(1, EMurimSeason::Spring, 1, 1200);
	TW->ForceWeather(EMurimWeatherState::Rain, true);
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

// T-ENG-05: UMurimUserSettings persistence, 1280x720 minimum resize clamp, and unavailable-resolution fallback.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimUserSettingsT05Test,
	"MurimGame.Runtime.T_ENG_05_UserSettingsPersistenceAndFallback",
	GMurimSystemTestFlags)

bool FMurimUserSettingsT05Test::RunTest(const FString& Parameters)
{
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_05_UserSettings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	UMurimUserSettings* Writer = NewObject<UMurimUserSettings>();
	Writer->ApplyDisplaySettings(EMurimWindowModeOption::Windowed, 1600, 900, false, TempIni);
	Writer->SetCameraSettingsImmediate(false, 1.75f, TempIni);

	UMurimUserSettings* Reader = NewObject<UMurimUserSettings>();
	Reader->LoadFromConfig(TempIni);
	TestEqual(TEXT("T-ENG-05 Reload WindowMode"), static_cast<uint8>(Reader->GetWindowMode()), static_cast<uint8>(EMurimWindowModeOption::Windowed));
	TestEqual(TEXT("T-ENG-05 Reload Width"), Reader->GetResolutionWidth(), 1600);
	TestEqual(TEXT("T-ENG-05 Reload Height"), Reader->GetResolutionHeight(), 900);
	TestFalse(TEXT("T-ENG-05 Reload VSync"), Reader->IsVSyncEnabled());
	TestFalse(TEXT("T-ENG-05 Reload EdgePan"), Reader->IsScreenEdgePanningEnabled());
	TestTrue(TEXT("T-ENG-05 Reload Sensitivity"), FMath::IsNearlyEqual(Reader->GetCameraSensitivity(), 1.75f, 1e-4f));

	const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(FIntPoint(800, 600));
	TestEqual(TEXT("T-ENG-05 Min resize width == 1280"), Clamped.X, 1280);
	TestEqual(TEXT("T-ENG-05 Min resize height == 720"), Clamped.Y, 720);

	// Unavailable resolution fallback (3840x2160 saved in INI on 1920x1080 monitor)
	const FString StaleIniText = TEXT(
		"[/Script/MurimGame.MurimUserSettings]\n"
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
	TestEqual(TEXT("T-ENG-05 Fallback mode BorderlessWindowed"), static_cast<uint8>(Reader->GetWindowMode()), static_cast<uint8>(EMurimWindowModeOption::BorderlessWindowed));
	TestEqual(TEXT("T-ENG-05 Fallback native width 1920"), Reader->GetResolutionWidth(), 1920);
	TestEqual(TEXT("T-ENG-05 Fallback native height 1080"), Reader->GetResolutionHeight(), 1080);

	IFileManager::Get().Delete(*TempIni, false, true);
	return true;
}

// T-ENG-06: Bounded JSON config rejection (>64 KiB & malformed), Shipping gate check, and zero-PII telemetry audit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimConfigAndPlaytestHooksT06Test,
	"MurimGame.Runtime.T_ENG_06_ConfigBoundsShippingGateAndPrivacy",
	GMurimSystemTestFlags)

bool FMurimConfigAndPlaytestHooksT06Test::RunTest(const FString& Parameters)
{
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
	TestFalse(TEXT("T-ENG-06 Reject oversized >64 KiB JSON"), UMurimConfigFileLoader::LoadClockConfig(ClockOut, OversizedPath));
	TestEqual(TEXT("T-ENG-06 Oversized falls back to default"), ClockOut.InitialYear, 1);

	FMurimCameraConfig CamOut;
	CamOut.HomeZoomCm = 1234.0;
	TestFalse(TEXT("T-ENG-06 Reject malformed JSON"), UMurimConfigFileLoader::LoadCameraConfig(CamOut, MalformedPath));
	TestEqual(TEXT("T-ENG-06 Malformed falls back to default"), CamOut.HomeZoomCm, 9500.0);

	IFileManager::Get().Delete(*OversizedPath, false, true);
	IFileManager::Get().Delete(*MalformedPath, false, true);

#if !UE_BUILD_SHIPPING
	TestTrue(TEXT("T-ENG-06 Dev hooks enabled in non-Shipping build"), UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild());

	// Audit telemetry JSON for zero local user paths or PII
	UGameInstance* TempGI = NewObject<UGameInstance>();
	UMurimPlaytestHookSubsystem* Hooks = NewObject<UMurimPlaytestHookSubsystem>(TempGI);
	const FString Telemetry = Hooks->BuildSanitizedTelemetryJson(TEXT("T-ENG-06"));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /Users/"), Telemetry.Contains(TEXT("/Users/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /home/"), Telemetry.Contains(TEXT("/home/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits C:\\Users"), Telemetry.Contains(TEXT("C:\\Users")));
	TestTrue(TEXT("T-ENG-06 Telemetry contains checkId"), Telemetry.Contains(TEXT("T-ENG-06")));
#else
	TestFalse(TEXT("T-ENG-06 Dev hooks compiled out in Shipping build"), UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild());
#endif

	return true;
}

#if !UE_BUILD_SHIPPING
namespace
{
UNiagaraComponent* SpawnTaggedVfxActor(UWorld* World, const FName& Tag, const FVector& Location, const TCHAR* Name)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), Location, FRotator::ZeroRotator, Params);
	Actor->Tags.Add(Tag);
	UNiagaraComponent* Comp = NewObject<UNiagaraComponent>(Actor, Name);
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
	    TEXT("\"puddleGainRainPerTick\":"),
	    TEXT("\"puddleLossClearPerTick\":"),
	    TEXT("\"puddleLossMistPerTick\":"),
	    TEXT("\"puddleLossWinterPerTick\":"),
	    TEXT("\"puddleMinWetness\":"),
	    TEXT("\"morningMistSlewPerTick\":"),
	    TEXT("\"sunbeamSlewPerTick\":"),
	    TEXT("\"ambientSlewPerTick\":"),
	    TEXT("\"windGustBaseScale\":"),
	    TEXT("\"windGustWaveScale\":"),
	};
	TArray<FString> Lines;
	FullJsonText.ParseIntoArrayLines(Lines);
	TArray<FString> FilteredLines;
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
	}
	FFileHelper::SaveStringToFile(FString::Join(FilteredLines, TEXT("\n")), *CompatPath);

	FMurimWeatherConfig CompatCfg;
	Test.TestTrue(TEXT("T-ENG-13 v0.1.0 schemaVersion:1 WeatherConfig without v0.1.1 keys loads cleanly"),
	              UMurimConfigFileLoader::LoadWeatherConfig(CompatCfg, CompatPath));
	Test.TestTrue(TEXT("T-ENG-13 Optional v0.1.1 field retains compiled default (PuddleGainRainPerTick)"),
	              FMath::IsNearlyEqual(CompatCfg.PuddleGainRainPerTick, 0.0035, 1e-6));

	const FString BadPath = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_13_InvalidV011.json"));
	const FString BadJson = FullJsonText.Replace(TEXT("\"puddleGainRainPerTick\": 0.0035"),
	                                             TEXT("\"puddleGainRainPerTick\": 99.0"));
	FFileHelper::SaveStringToFile(BadJson, *BadPath);
	Test.AddExpectedError(TEXT("failed validation"), EAutomationExpectedErrorFlags::Contains, 1);
	FMurimWeatherConfig InvalidCfg;
	Test.TestFalse(TEXT("T-ENG-13 Out-of-range v0.1.1 key rejects safely"),
	               UMurimConfigFileLoader::LoadWeatherConfig(InvalidCfg, BadPath));

	IFileManager::Get().Delete(*CompatPath, false, true);
	IFileManager::Get().Delete(*BadPath, false, true);
}
} // namespace
#endif

// T-ENG-13: Bind all 8 tagged Niagara systems (ART-009 + ART-019), verify EC-17 gating, WindVector alignment,
// anchor preservation (no focus teleport on ValleyMist/BlossomPetals/Fireflies), Pause freeze (EC-16), and v0.1.0 JSON compat.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimEightVfxAndConfigCompatT13Test,
	"MurimGame.Runtime.T_ENG_13_EightNiagaraBindingsAndPauseFreeze",
	GMurimSystemTestFlags)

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
	const FVector MoteAnchor(-9600.0, 12800.0, 950.0);
	const FVector FireflyAnchor(-34000.0, 21000.0, 400.0);
	UNiagaraComponent* MistComp = SpawnTaggedVfxActor(World, MurimSceneTags::ValleyMistVfx, MistAnchor, TEXT("T13_Mist"));
	UNiagaraComponent* RainComp = SpawnTaggedVfxActor(World, MurimSceneTags::RainVfx, FVector::ZeroVector, TEXT("T13_Rain"));
	UNiagaraComponent* SnowComp = SpawnTaggedVfxActor(World, MurimSceneTags::SnowVfx, FVector::ZeroVector, TEXT("T13_Snow"));
	UNiagaraComponent* LeavesComp = SpawnTaggedVfxActor(World, MurimSceneTags::AutumnLeavesVfx, FVector::ZeroVector, TEXT("T13_Leaves"));
	UNiagaraComponent* PetalsComp = SpawnTaggedVfxActor(World, MurimSceneTags::BlossomPetalsVfx, PetalAnchor, TEXT("T13_Petals"));
	UNiagaraComponent* MotesComp = SpawnTaggedVfxActor(World, MurimSceneTags::SunlitMotesVfx, MoteAnchor, TEXT("T13_Motes"));
	UNiagaraComponent* FirefliesComp = SpawnTaggedVfxActor(World, MurimSceneTags::FirefliesVfx, FireflyAnchor, TEXT("T13_Fireflies"));
	UNiagaraComponent* GustComp = SpawnTaggedVfxActor(World, MurimSceneTags::WindGustVfx, FVector::ZeroVector, TEXT("T13_WindGust"));

	UNiagaraComponent* AllComps[8] = {
	    MistComp, RainComp, SnowComp, LeavesComp, PetalsComp, MotesComp, FirefliesComp, GustComp};

	TW->ResolveWorldBindings();
	TW->StartNewSession();
	TW->SetPaused(false);

	// 1. Spring Clear Day (EC-17 + WindVector + anchor preservation)
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 1200);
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
	const FVector3f ExpWind(static_cast<float>(SnapDay.WindDirection.X * SnapDay.WindGustStrength),
	                        static_cast<float>(SnapDay.WindDirection.Y * SnapDay.WindGustStrength), 0.0f);
	TestTrue(TEXT("T-ENG-13 WindGust User.WindVector aligns with WindDirection * WindGustStrength"),
	         ReadVfxVec3Param(GustComp, MurimNiagaraParams::WindVector).Equals(ExpWind, 1e-3f));
	TestTrue(TEXT("T-ENG-13 ValleyMist keeps world anchor (no foreground teleport)"),
	         MistComp->GetOwner()->GetActorLocation().Equals(MistAnchor, 1.0));
	TestTrue(TEXT("T-ENG-13 BlossomPetals keeps grove anchor"),
	         PetalsComp->GetOwner()->GetActorLocation().Equals(PetalAnchor, 1.0));
	TestTrue(TEXT("T-ENG-13 SunlitMotes keeps sunlit grove anchor (no water/cliff teleport)"),
	         MotesComp->GetOwner()->GetActorLocation().Equals(MoteAnchor, 1.0));
	TestTrue(TEXT("T-ENG-13 Fireflies keeps corridor anchor"),
	         FirefliesComp->GetOwner()->GetActorLocation().Equals(FireflyAnchor, 1.0));

	// 2. Spring Clear Dusk (Fireflies active)
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 1920);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestTrue(TEXT("T-ENG-13 Spring Clear Dusk Fireflies == 1.0"),
	         FMath::IsNearlyEqual(ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 1.0f, 1e-3f));

	// 3. Summer Rain Night (petals/motes/fireflies suppressed, rain active)
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 2250);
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

	// 4. Winter Snow (all warm ambient VFX suppressed, Snow == 1.0)
	TW->ForceClockState(1, EMurimSeason::Winter, 3, 1100);
	TW->ForceWeather(EMurimWeatherState::Snow, true);
	TestEqual(TEXT("T-ENG-13 Winter Snow Snow == 1.0"),
	          ReadVfxFloatParam(SnowComp, MurimNiagaraParams::SpawnRateScale), 1.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow BlossomPetals == 0.0"),
	          ReadVfxFloatParam(PetalsComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow SunlitMotes == 0.0"),
	          ReadVfxFloatParam(MotesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);
	TestEqual(TEXT("T-ENG-13 Winter Snow Fireflies == 0.0"),
	          ReadVfxFloatParam(FirefliesComp, MurimNiagaraParams::SpawnRateScale), 0.0f);

	// 5. Pause freezes all 8 Niagara components identically (EC-16)
	TW->SetPaused(true);
	TW->Tick(0.05f);
	for (int32 Idx = 0; Idx < 8; ++Idx)
	{
		TestEqual(FString::Printf(TEXT("T-ENG-13 Comp[%d] User.SimulationSpeed == 0 on Pause"), Idx),
		          ReadVfxFloatParam(AllComps[Idx], MurimNiagaraParams::SimulationSpeed), 0.0f);
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] IsPaused == true on Pause"), Idx),
		         AllComps[Idx]->IsPaused());
		TestEqual(FString::Printf(TEXT("T-ENG-13 Comp[%d] CustomTimeDilation == 0 on Pause"), Idx),
		          AllComps[Idx]->GetCustomTimeDilation(), 0.0f);
	}

	TW->SetPaused(false);
	TW->Tick(0.05f);
	for (int32 Idx = 0; Idx < 8; ++Idx)
	{
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] User.SimulationSpeed > 0 after Unpause"), Idx),
		         ReadVfxFloatParam(AllComps[Idx], MurimNiagaraParams::SimulationSpeed) > 0.0f);
		TestFalse(FString::Printf(TEXT("T-ENG-13 Comp[%d] unpaused after Unpause"), Idx),
		          AllComps[Idx]->IsPaused());
		TestTrue(FString::Printf(TEXT("T-ENG-13 Comp[%d] CustomTimeDilation > 0 after Unpause"), Idx),
		         AllComps[Idx]->GetCustomTimeDilation() > 0.0f);
	}
#endif
	return true;
}

// T-ENG-14: CachedSunLight light shafts, CachedHeightFog + LocalFogVolume gating (Spring Clear Dawn vs
// Winter Clear Dawn per EC-21), zero redundant MarkRenderStateDirty() on unchanged ticks, and Night MoonLight specular.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimLightingShaftsLocalFogT14Test,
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
	ADirectionalLight* SunActor = World->SpawnActor<ADirectionalLight>(ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	SunActor->Tags.Add(MurimSceneTags::SunLight);
	SunActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	ADirectionalLight* MoonActor = World->SpawnActor<ADirectionalLight>(ADirectionalLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	MoonActor->Tags.Add(MurimSceneTags::MoonLight);
	MoonActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	ASkyLight* SkyActor = World->SpawnActor<ASkyLight>(ASkyLight::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	SkyActor->GetLightComponent()->SetMobility(EComponentMobility::Movable);

	AExponentialHeightFog* FogActor = World->SpawnActor<AExponentialHeightFog>(AExponentialHeightFog::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	FogActor->Tags.Add(MurimSceneTags::HeightFog);

	AActor* LocalFogActor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	LocalFogActor->Tags.Add(MurimSceneTags::LocalFog);
	ULocalFogVolumeComponent* LocalFogComp = NewObject<ULocalFogVolumeComponent>(LocalFogActor, TEXT("T14_LocalFog"));
	LocalFogComp->RegisterComponent();
	LocalFogActor->SetRootComponent(LocalFogComp);

	AActor* CanopyActor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	CanopyActor->Tags.Add(MurimSceneTags::CanopyShafts);

	const UDirectionalLightComponent* SunComp = Cast<UDirectionalLightComponent>(SunActor->GetLightComponent());
	const UDirectionalLightComponent* MoonComp = Cast<UDirectionalLightComponent>(MoonActor->GetLightComponent());
	const UExponentialHeightFogComponent* FogComp = FogActor->GetComponent();

	TW->ResolveWorldBindings();
	TW->StartNewSession();
	TW->SetPaused(false);

	// 1. Spring Clear Dawn: light-shaft bloom active, morning mist lifted on HeightFog + LocalFogVolume
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	const float SpringDawnFogDensity = FogComp->FogDensity;
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun LightShaftBloom enabled"), static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun LightShaftOcclusion enabled"), static_cast<bool>(SunComp->bEnableLightShaftOcclusion));
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun BloomScale in (0, 0.28]"), SunComp->BloomScale > 0.0f && SunComp->BloomScale <= 0.28f + 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun BloomThreshold <= 0.50"), SunComp->BloomThreshold <= 0.50f + 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn Sun VolumetricScatteringIntensity >= 2.0"), SunComp->VolumetricScatteringIntensity >= 2.0f - 1e-4f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn HeightFog StartDistance <= 14000"), FogComp->StartDistance <= 14000.0f + 1.0f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn HeightFog MaxOpacity <= 0.36"), FogComp->FogMaxOpacity <= 0.36f + 1e-3f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn LocalFogVolume extinction > 0"), LocalFogComp->RadialFogExtinction > 0.0f);
	TestTrue(TEXT("T-ENG-14 Spring Clear Dawn CanopyShafts hidden outside Day"), CanopyActor->IsHidden());

	// 2. Winter Clear Dawn: LocalFogVolume extinction strictly 0.0, HeightFog drops to clear baseline (EC-21)
	TW->ForceClockState(1, EMurimSeason::Winter, 2, 600);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn LocalFogVolume RadialFogExtinction == 0.0 (EC-21)"), LocalFogComp->RadialFogExtinction, 0.0f);
	TestEqual(TEXT("T-ENG-14 Winter Clear Dawn LocalFogVolume HeightFogExtinction == 0.0 (EC-21)"), LocalFogComp->HeightFogExtinction, 0.0f);
	TestTrue(TEXT("T-ENG-14 Winter Clear Dawn HeightFog drops below Spring Clear Dawn"), FogComp->FogDensity < SpringDawnFogDensity);

	// 3. Summer Clear Day: light shafts + CanopyShafts visible, LocalFogVolume == 0.0
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 1200);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestTrue(TEXT("T-ENG-14 Summer Clear Day Sun LightShaftBloom enabled"), static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestTrue(TEXT("T-ENG-14 Summer Clear Day Sun BloomScale in (0, 0.28]"), SunComp->BloomScale > 0.0f && SunComp->BloomScale <= 0.28f + 1e-4f);
	TestFalse(TEXT("T-ENG-14 Summer Clear Day CanopyShafts visible"), CanopyActor->IsHidden());
	TestEqual(TEXT("T-ENG-14 Summer Clear Day LocalFogVolume == 0.0"), LocalFogComp->RadialFogExtinction, 0.0f);

	// 4. Spring OvercastMist: light shafts off (0.0), LocalFogVolume active, HeightFog <= 0.56
	TW->ForceClockState(1, EMurimSeason::Spring, 2, 1200);
	TW->ForceWeather(EMurimWeatherState::OvercastMist, true);
	TestFalse(TEXT("T-ENG-14 OvercastMist Sun LightShaftBloom disabled"), static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestEqual(TEXT("T-ENG-14 OvercastMist Sun BloomScale == 0.0"), SunComp->BloomScale, 0.0f);
	TestTrue(TEXT("T-ENG-14 OvercastMist LocalFogVolume extinction > 0"), LocalFogComp->RadialFogExtinction > 0.0f);
	TestTrue(TEXT("T-ENG-14 OvercastMist CanopyShafts hidden"), CanopyActor->IsHidden());

	// 5. Summer Clear Night: Sun shafts off, MoonLight Night Intensity >= 1.4 and SpecularScale >= 1.8 (AC-030)
	TW->ForceClockState(1, EMurimSeason::Summer, 2, 2300);
	TW->ForceWeather(EMurimWeatherState::Clear, true);
	TestFalse(TEXT("T-ENG-14 Night Sun LightShaftBloom disabled"), static_cast<bool>(SunComp->bEnableLightShaftBloom));
	TestEqual(TEXT("T-ENG-14 Night Sun BloomScale == 0.0"), SunComp->BloomScale, 0.0f);
	TestTrue(TEXT("T-ENG-14 Night MoonLight Intensity >= 1.4"), MoonComp->Intensity >= 1.4f);
	TestTrue(TEXT("T-ENG-14 Night MoonLight SpecularScale >= 2.5"), MoonComp->SpecularScale >= 2.5f);
	const double NightMoonZUp = -MoonActor->GetActorForwardVector().Z;
	TestTrue(TEXT("T-ENG-14 Night MoonLight elevation in [25, 34] deg for water reflection"),
	         NightMoonZUp >= FMath::Sin(FMath::DegreesToRadians(25.0)) - 1e-2 && NightMoonZUp <= 0.56);

	// 6. Unchanged ticks must skip MarkRenderStateDirty() on LocalFogVolume, lights, and HeightFog
	TW->SetPaused(true);
	World->SendAllEndOfFrameUpdates();
	const uint64 DirtyCountBefore = TW->GetLocalFogDirtyUpdateCount();
	for (int32 TickIdx = 0; TickIdx < 20; ++TickIdx)
	{
		TW->Tick(0.05f);
	}
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep LocalFogVolume IsRenderStateDirty == false"), LocalFogComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep SunLight IsRenderStateDirty == false"), SunComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep MoonLight IsRenderStateDirty == false"), MoonComp->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep SkyLight IsRenderStateDirty == false"), SkyActor->GetLightComponent()->IsRenderStateDirty());
	TestFalse(TEXT("T-ENG-14 Unchanged ticks keep HeightFog IsRenderStateDirty == false"), FogComp->IsRenderStateDirty());
	TestEqual(TEXT("T-ENG-14 Unchanged ticks trigger zero redundant MarkRenderStateDirty() calls"),
	          TW->GetLocalFogDirtyUpdateCount(), DirtyCountBefore);
#endif
	return true;
}
