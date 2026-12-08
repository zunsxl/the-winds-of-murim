#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/GameInstance.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "MurimClockModel.h"
#include "MurimWeatherSeasonModel.h"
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
#else
	TestFalse(TEXT("T-ENG-06 Dev hooks compiled out in Shipping build"), UMurimPlaytestHookSubsystem::AreDevHooksEnabledInBuild());
#endif

	// Audit telemetry JSON for zero local user paths or PII
	UGameInstance* TempGI = NewObject<UGameInstance>();
	UMurimPlaytestHookSubsystem* Hooks = NewObject<UMurimPlaytestHookSubsystem>(TempGI);
	const FString Telemetry = Hooks->BuildSanitizedTelemetryJson(TEXT("T-ENG-06"));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /Users/"), Telemetry.Contains(TEXT("/Users/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits /home/"), Telemetry.Contains(TEXT("/home/")));
	TestFalse(TEXT("T-ENG-06 Telemetry omits C:\\Users"), Telemetry.Contains(TEXT("C:\\Users")));
	TestTrue(TEXT("T-ENG-06 Telemetry contains checkId"), Telemetry.Contains(TEXT("T-ENG-06")));

	return true;
}
