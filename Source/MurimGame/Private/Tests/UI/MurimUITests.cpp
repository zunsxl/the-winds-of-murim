#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimCameraRig.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/SizeBox.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Input/Events.h"
#include "Misc/AutomationTest.h"
#include "Misc/Paths.h"
#include "Settings/MurimUserSettings.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "UI/MurimUISubsystem.h"

namespace
{
	constexpr EAutomationTestFlags GMurimUiTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;

	struct FMurimUiTestRig
	{
		TUniquePtr<FMurimScopedTestWorld> ScopedWorld;
		UWorld* World = nullptr;
		AMurimGameMode* GM = nullptr;
		AMurimPlayerController* PC = nullptr;
		AMurimCameraRig* Rig = nullptr;
		UMurimTimeWeatherSubsystem* TW = nullptr;
		UMurimUISubsystem* UI = nullptr;

		bool Init()
		{
			ScopedWorld = MakeUnique<FMurimScopedTestWorld>(false, AMurimGameMode::StaticClass());
			World = ScopedWorld->World;
			if (!World)
			{
				return false;
			}
			FActorSpawnParameters SpawnParams;
			SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
			World->InitializeActorsForPlay(FURL());
			World->BeginPlay();

			GM = World->GetAuthGameMode<AMurimGameMode>();
			TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
			UI = World->GetSubsystem<UMurimUISubsystem>();
			Rig = GM ? GM->GetCameraRig() : nullptr;
			if (UI)
			{
				UI->EnsureUiInitialized();
			}
			return GM && PC && Rig && TW && UI;
		}
	};
}

// T-ENG-07: UMurimHudBarWidget binds UMurimTimeWeatherSubsystem across all 4 seasons, 4 weather states, 4 phases, and clock speeds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimHudBarBindingT07Test,
	"MurimGame.UI.T_ENG_07_HudBarTimeWeatherAndClockStates",
	GMurimUiTestFlags)

bool FMurimHudBarBindingT07Test::RunTest(const FString& Parameters)
{
	// Verify UIThemeConfig.json <= 64 KiB, schemaVersion == 1, and ART_README §3.2 layout values
	const FString ThemePath = UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::UiThemeConfig);
	const int64 ThemeBytes = IFileManager::Get().FileSize(*ThemePath);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json exists and <= 64 KiB"), ThemeBytes > 0 && ThemeBytes <= MurimConfigLimits::MaxJsonFileBytes);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-07 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimUIStyleHelper* Helper = Setup.UI->GetStyleHelper();
	TestNotNull(TEXT("T-ENG-07 StyleHelper valid"), Helper);
	TestTrue(TEXT("T-ENG-07 UIThemeConfig.json loaded cleanly"), Helper && Helper->DidLoadFromDisk());
	if (Helper)
	{
		TestEqual(TEXT("T-ENG-07 UIThemeConfig schemaVersion == 1"), Helper->GetTheme().SchemaVersion, 1);
		TestTrue(TEXT("T-ENG-07 Cursor default hotspot (0.0625, 0.0625)"), Helper->GetTheme().CursorDefaultHotspot.Equals(FVector2D(0.0625, 0.0625), 1e-4));
		TestTrue(TEXT("T-ENG-07 Cursor drag hotspot (0.5, 0.5)"), Helper->GetTheme().CursorCameraDragHotspot.Equals(FVector2D(0.5, 0.5), 1e-4));
	}

	Setup.GM->StartNewSession();
	UMurimHudBarWidget* Hud = Setup.UI->GetHudBarWidget();
	TestNotNull(TEXT("T-ENG-07 HudBarWidget exists"), Hud);
	if (!Hud)
	{
		return false;
	}

	TestEqual(TEXT("T-ENG-07 Initial calendar text"), Hud->GetCalendarText(), FString(TEXT("Year 1 \u00B7 Spring \u00B7 Day 1")));
	TestEqual(TEXT("T-ENG-07 Initial phase Day"), Hud->GetDayPhaseText(), FString(TEXT("Day")));
	TestEqual(TEXT("T-ENG-07 Initial weather Clear"), Hud->GetWeatherText(), FString(TEXT("Clear")));
	TestTrue(TEXT("T-ENG-07 Initial dial angle == 112.5 deg (07:30)"), FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), 112.5f, 0.25f));
	TestEqual(TEXT("T-ENG-07 Initial Normal speed Selected"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Normal)), static_cast<uint8>(EMurimControlState::Selected));
	TestEqual(TEXT("T-ENG-07 Initial Pause Idle"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Paused)), static_cast<uint8>(EMurimControlState::Idle));

	const FMargin HudPad = Hud->GetHudBarPadding();
	TestTrue(TEXT("T-ENG-07 HudBar horizontal padding >= 26 px clears corner fretwork"), HudPad.Left >= 26.0f && HudPad.Right >= 26.0f);
	TestTrue(TEXT("T-ENG-07 Sun/Moon dial enlarged to 50x50 px"), Hud->GetDialSizePx().Equals(FVector2D(50.0, 50.0), 0.1));
	TestFalse(TEXT("T-ENG-07 Duplicate SeasonLabelText widget removed"), Hud->HasDuplicateSeasonLabelWidget());
	TestNotNull(TEXT("T-ENG-07 Title DividerSizeBox valid"), Setup.UI->GetTitleScreenWidget()->GetDividerSizeBox());
	if (USizeBox* TitleDiv = Setup.UI->GetTitleScreenWidget()->GetDividerSizeBox())
	{
		TestTrue(TEXT("T-ENG-07 Title DividerSizeBox width >= 340 and height == 18"),
			TitleDiv->GetWidthOverride() >= 340.0f && FMath::IsNearlyEqual(TitleDiv->GetHeightOverride(), 18.0f, 0.1f));
	}
	TestNotNull(TEXT("T-ENG-07 Settings DividerSizeBox valid"), Setup.UI->GetSettingsModalWidget()->GetDividerSizeBox());
	if (USizeBox* ModalDiv = Setup.UI->GetSettingsModalWidget()->GetDividerSizeBox())
	{
		TestTrue(TEXT("T-ENG-07 Settings DividerSizeBox width >= 660 and height == 18"),
			ModalDiv->GetWidthOverride() >= 660.0f && FMath::IsNearlyEqual(ModalDiv->GetHeightOverride(), 18.0f, 0.1f));
	}

#if !UE_BUILD_SHIPPING
	// Sweep all 4 seasons and 4 phases
	const EMurimSeason Seasons[] = {EMurimSeason::Spring, EMurimSeason::Summer, EMurimSeason::Autumn, EMurimSeason::Winter};
	const TCHAR* SeasonNames[] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
	const int32 PhaseTicks[] = {600, 1200, 1900, 2200};
	const TCHAR* PhaseNames[] = {TEXT("Dawn"), TEXT("Day"), TEXT("Dusk"), TEXT("Night")};
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		Setup.TW->ForceClockState(1, Seasons[Idx], Idx + 1, PhaseTicks[Idx]);
		Hud->RefreshFromTimeWeather();
		TestEqual(TEXT("T-ENG-07 Season label matches"), Hud->GetSeasonText(), FString(SeasonNames[Idx]));
		TestEqual(TEXT("T-ENG-07 Phase label matches"), Hud->GetDayPhaseText(), FString(PhaseNames[Idx]));
		const float ExpectedDial = (static_cast<float>(PhaseTicks[Idx]) / 2400.0f) * 360.0f;
		TestTrue(TEXT("T-ENG-07 Sun/Moon dial angle matches TimeOfDay01"), FMath::IsNearlyEqual(Hud->GetSunMoonDialAngleDeg(), ExpectedDial, 0.5f));
	}

	// Sweep all 4 weather states
	const EMurimWeatherState Weathers[] = {EMurimWeatherState::Clear, EMurimWeatherState::OvercastMist, EMurimWeatherState::Rain, EMurimWeatherState::Snow};
	const TCHAR* WeatherNames[] = {TEXT("Clear"), TEXT("Overcast / Valley Mist"), TEXT("Rain"), TEXT("Snow")};
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		if (Idx == 3)
		{
			Setup.TW->ForceClockState(1, EMurimSeason::Winter, 2, 1100);
		}
		else
		{
			Setup.TW->ForceClockState(1, EMurimSeason::Spring, 2, 1100);
		}
		Setup.TW->ForceWeather(Weathers[Idx], true);
		Hud->RefreshFromTimeWeather();
		TestEqual(TEXT("T-ENG-07 Weather label matches"), Hud->GetWeatherText(), FString(WeatherNames[Idx]));
	}
#endif

	// EC-8: Pause highlights Pause ALONE and preserves Fast on resume
	Hud->ClickFastButton();
	TestEqual(TEXT("T-ENG-07 Fast Selected"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Fast)), static_cast<uint8>(EMurimControlState::Selected));
	Hud->ClickPauseButton();
	TestEqual(TEXT("T-ENG-07 Pause Selected when paused"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Paused)), static_cast<uint8>(EMurimControlState::Selected));
	TestEqual(TEXT("T-ENG-07 Fast Idle while paused"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Fast)), static_cast<uint8>(EMurimControlState::Idle));
	TestFalse(TEXT("T-ENG-07 Pause has non-color Selected seal marker"), Hud->GetClockButtonMarker(EMurimClockSpeed::Paused).IsEmpty());

	Hud->ClickPauseButton();
	TestEqual(TEXT("T-ENG-07 Unpause restores Fast Selected"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Fast)), static_cast<uint8>(EMurimControlState::Selected));

	Hud->ClickPauseButton();
	Hud->ClickFastestButton();
	TestFalse(TEXT("T-ENG-07 Selecting Fastest unpauses clock"), Setup.TW->IsPaused());
	TestEqual(TEXT("T-ENG-07 Fastest Selected"), static_cast<uint8>(Hud->GetClockButtonState(EMurimClockSpeed::Fastest)), static_cast<uint8>(EMurimControlState::Selected));

	return true;
}

// T-ENG-08: UMurimCompassWidget needle equals -CameraYawDeg within 0.1 deg and click triggers North reset preserving focus/zoom/pitch.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCompassRotationAndResetT08Test,
	"MurimGame.UI.T_ENG_08_CompassRotationAndNorthReset",
	GMurimUiTestFlags)

bool FMurimCompassRotationAndResetT08Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-08 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	Setup.GM->StartNewSession();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	TestNotNull(TEXT("T-ENG-08 CompassWidget exists"), Compass);
	if (!Compass)
	{
		return false;
	}

#if !UE_BUILD_SHIPPING
	const double YawSamples[] = {0.0, 45.0, 90.0, 180.0, 270.0, 359.0};
	for (double Yaw : YawSamples)
	{
		Setup.Rig->SetCameraPoseForPlaytest(12000.0, -8000.0, Yaw, 6500.0, 4.0);
		Compass->SyncFromCameraRig();
		TestTrue(
			TEXT("T-ENG-08 Needle angle == -CameraYawDeg within 0.1 deg"),
			FMath::IsNearlyEqual(Compass->GetNeedleAngleDeg(), static_cast<float>(-Yaw), 0.1f));
	}

	Setup.Rig->SetCameraPoseForPlaytest(12000.0, -8000.0, 135.0, 6500.0, 4.0);
	const FMurimCameraPose BeforeClick = Setup.Rig->GetPose();
	Compass->ClickCompass();
	for (int32 Step = 0; Step < 20; ++Step)
	{
		Setup.PC->PlayerTick(0.05f);
	}
	Compass->SyncFromCameraRig();

	const FMurimCameraPose AfterClick = Setup.Rig->GetPose();
	TestTrue(TEXT("T-ENG-08 Yaw settled to North (0 deg)"), FMath::IsNearlyEqual(AfterClick.YawDeg, 0.0, 0.5));
	TestTrue(TEXT("T-ENG-08 Needle settled to 0 deg"), FMath::IsNearlyEqual(Compass->GetNeedleAngleDeg(), 0.0f, 0.5f));
	TestTrue(TEXT("T-ENG-08 FocusX preserved on North reset"), FMath::IsNearlyEqual(AfterClick.FocusXCm, BeforeClick.FocusXCm, 1.0));
	TestTrue(TEXT("T-ENG-08 FocusY preserved on North reset"), FMath::IsNearlyEqual(AfterClick.FocusYCm, BeforeClick.FocusYCm, 1.0));
	TestTrue(TEXT("T-ENG-08 ArmLength preserved on North reset"), FMath::IsNearlyEqual(AfterClick.ArmLengthCm, BeforeClick.ArmLengthCm, 1.0));
	TestTrue(TEXT("T-ENG-08 Pitch preserved on North reset"), FMath::IsNearlyEqual(AfterClick.EffectivePitchDeg, BeforeClick.EffectivePitchDeg, 0.2));
#endif

	return true;
}

// T-ENG-09: F10 hides HUD, Esc menu opens/closes while preserving hidden-HUD state, second F10 restores HUD.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimF10PreservedAcrossEscT09Test,
	"MurimGame.UI.T_ENG_09_F10HudTogglePreservedAcrossEsc",
	GMurimUiTestFlags)

bool FMurimF10PreservedAcrossEscT09Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-09 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	TestFalse(TEXT("T-ENG-09 HUD hidden on TitleScreen"), Setup.UI->IsHudActuallyVisible());
	TestEqual(TEXT("T-ENG-09 TitleScreen visible on launch"), static_cast<uint8>(Setup.UI->GetTitleScreenWidget()->GetVisibility()), static_cast<uint8>(ESlateVisibility::Visible));

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-09 HUD visible after Start"), Setup.UI->IsHudActuallyVisible());
	TestEqual(TEXT("T-ENG-09 TitleScreen collapsed after Start"), static_cast<uint8>(Setup.UI->GetTitleScreenWidget()->GetVisibility()), static_cast<uint8>(ESlateVisibility::Collapsed));

	// First F10 -> hide HUD
	Setup.GM->ToggleHudVisibility();
	TestTrue(TEXT("T-ENG-09 bHudHidden true after F10"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD widgets collapsed after F10"), Setup.UI->IsHudActuallyVisible());

	// Open Esc menu -> PauseMenu visible, clock paused
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-09 PauseMenu visible"), static_cast<uint8>(Setup.UI->GetPauseMenuWidget()->GetVisibility()), static_cast<uint8>(ESlateVisibility::Visible));
	TestTrue(TEXT("T-ENG-09 Clock paused in Esc menu"), Setup.TW->IsPaused());

	// Close Esc menu -> HUD MUST stay hidden (EC-7, AC-015)
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-09 PauseMenu collapsed on Esc close"), static_cast<uint8>(Setup.UI->GetPauseMenuWidget()->GetVisibility()), static_cast<uint8>(ESlateVisibility::Collapsed));
	TestTrue(TEXT("T-ENG-09 bHudHidden preserved across Esc"), Setup.GM->IsHudHidden());
	TestFalse(TEXT("T-ENG-09 HUD remains hidden after closing Esc menu"), Setup.UI->IsHudActuallyVisible());

	// Second F10 -> restore HUD
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-09 bHudHidden false after second F10"), Setup.GM->IsHudHidden());
	TestTrue(TEXT("T-ENG-09 HUD restored after second F10"), Setup.UI->IsHudActuallyVisible());

	return true;
}

// T-ENG-10: Modal input capture blocks live-valley hotkeys and HUD pointer consumption blocks camera drag/zoom/edge-pan.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimModalInputAndPointerBlockingT10Test,
	"MurimGame.UI.T_ENG_10_ModalInputCaptureAndPointerBlocking",
	GMurimUiTestFlags)

bool FMurimModalInputAndPointerBlockingT10Test::RunTest(const FString& Parameters)
{
	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-10 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	// Title screen blocks live-valley hotkeys (EC-6, AC-024)
	TestFalse(TEXT("T-ENG-10 LiveValley input disabled on TitleScreen"), Setup.PC->IsLiveValleyInputEnabled());
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-10 F10 ignored on TitleScreen"), Setup.GM->IsHudHidden());

	Setup.GM->StartNewSession();
	TestTrue(TEXT("T-ENG-10 LiveValley input enabled after Start"), Setup.PC->IsLiveValleyInputEnabled());

	// Verify cursor switches to CameraDrag on RMB drag and reverts on release (ART-013)
	UMurimCursorWidget* Cursor = Setup.UI->GetCursorWidget();
	TestNotNull(TEXT("T-ENG-10 CursorWidget exists"), Cursor);
	if (Cursor)
	{
		TestEqual(TEXT("T-ENG-10 Cursor starts Default"), static_cast<uint8>(Cursor->GetCursorState()), static_cast<uint8>(EMurimCursorVisualState::Default));
		Setup.PC->InjectSyntheticMouseDrag(true, false, FVector2D(10.0f, 0.0f));
		TestEqual(TEXT("T-ENG-10 Cursor switches to CameraDrag on RMB"), static_cast<uint8>(Cursor->GetCursorState()), static_cast<uint8>(EMurimCursorVisualState::CameraDrag));
		Setup.PC->ClearHeldInputs();
		TestEqual(TEXT("T-ENG-10 Cursor reverts to Default on release"), static_cast<uint8>(Cursor->GetCursorState()), static_cast<uint8>(EMurimCursorVisualState::Default));
	}

	// HUD bar & Compass pointer consumption blocks camera drag, wheel zoom, and edge-pan (EC-4, AC-023)
	UMurimHudBarWidget* Hud = Setup.UI->GetHudBarWidget();
	UMurimCompassWidget* Compass = Setup.UI->GetCompassWidget();
	const FMurimCameraPose PoseBeforeHover = Setup.Rig->GetPose();

	const FPointerEvent DummyMouse;
	Hud->HandleSimulatedMouseEnter(DummyMouse);
	TestTrue(TEXT("T-ENG-10 PointerOverHud true over HudBar"), Setup.PC->IsPointerOverHud());
	TestFalse(TEXT("T-ENG-10 Edge-pan suspended over HudBar"), Setup.PC->IsEdgePanAllowed());
	TestTrue(TEXT("T-ENG-10 HudBar consumes mouse down"), Hud->HandleSimulatedMouseDown(DummyMouse).IsEventHandled());
	TestTrue(TEXT("T-ENG-10 HudBar consumes mouse wheel"), Hud->HandleSimulatedMouseWheel(DummyMouse).IsEventHandled());

	Setup.PC->InjectSyntheticMouseDrag(true, false, FVector2D(40.0f, 40.0f));
	Setup.PC->InjectSyntheticWheelNotches(3.0f);
	Setup.PC->PlayerTick(0.05f);
	TestFalse(TEXT("T-ENG-10 Camera drag blocked over HudBar"), Setup.PC->IsCameraDragActive());
	TestEqual(TEXT("T-ENG-10 FocusX unchanged while over HudBar"), Setup.Rig->GetPose().FocusXCm, PoseBeforeHover.FocusXCm);
	TestEqual(TEXT("T-ENG-10 ArmLength unchanged while over HudBar"), Setup.Rig->GetPose().ArmLengthCm, PoseBeforeHover.ArmLengthCm);

	Hud->HandleSimulatedMouseLeave(DummyMouse);
	TestFalse(TEXT("T-ENG-10 PointerOverHud false after leaving HudBar"), Setup.PC->IsPointerOverHud());

	Compass->HandleSimulatedMouseEnter(DummyMouse);
	TestTrue(TEXT("T-ENG-10 PointerOverHud true over Compass"), Setup.PC->IsPointerOverHud());
	TestTrue(TEXT("T-ENG-10 Compass consumes mouse wheel"), Compass->HandleSimulatedMouseWheel(DummyMouse).IsEventHandled());
	Compass->HandleSimulatedMouseLeave(DummyMouse);

	// Esc menu & Settings modal block live-valley hotkeys (EC-6, AC-024)
	Setup.GM->OpenPauseMenu();
	TestFalse(TEXT("T-ENG-10 LiveValley input disabled in PauseMenu"), Setup.PC->IsLiveValleyInputEnabled());
	const FMurimCameraPose PoseInModal = Setup.Rig->GetPose();
	Setup.PC->InjectSyntheticKeyAxis(1, 1, 1, 1, true);
	Setup.PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-10 Camera stationary during PauseMenu"), Setup.Rig->GetPose().FocusXCm, PoseInModal.FocusXCm);

	Setup.GM->OpenSettingsModal(EMurimModalCaller::PauseMenu);
	TestFalse(TEXT("T-ENG-10 LiveValley input disabled in SettingsModal"), Setup.PC->IsLiveValleyInputEnabled());
	Setup.GM->ToggleHudVisibility();
	TestFalse(TEXT("T-ENG-10 F10 ignored during SettingsModal"), Setup.GM->IsHudHidden());

	return true;
}

// T-ENG-11: UMurimSettingsModalWidget Apply/Resolution disabled rules, immediate Camera edits, Controls Reference, Esc return, and 5x6 ART-014 states.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimSettingsModalAndStatesT11Test,
	"MurimGame.UI.T_ENG_11_SettingsModalRulesAndControlStates",
	GMurimUiTestFlags)

bool FMurimSettingsModalAndStatesT11Test::RunTest(const FString& Parameters)
{
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Tests/T_ENG_11_Settings.ini"));
	IFileManager::Get().Delete(*TempIni, false, true);

	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	Settings->ApplyDisplaySettings(EMurimWindowModeOption::BorderlessWindowed, 1920, 1080, true, TempIni);
	Settings->SetCameraSettingsImmediate(true, 1.0f, TempIni);

	FMurimUiTestRig Setup;
	TestTrue(TEXT("T-ENG-11 Test world and UI subsystem initialized"), Setup.Init());
	if (!Setup.UI)
	{
		return false;
	}

	UMurimSettingsModalWidget* Modal = Setup.UI->GetSettingsModalWidget();
	TestNotNull(TEXT("T-ENG-11 SettingsModalWidget exists"), Modal);
	if (!Modal)
	{
		return false;
	}
	Modal->SetConfigIniOverride(TempIni);

	// Open from TitleScreen
	Setup.UI->GetTitleScreenWidget()->ClickSettings();
	TestEqual(TEXT("T-ENG-11 Opened from TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::SettingsModal));
	TestFalse(TEXT("T-ENG-11 Apply disabled initially"), Modal->IsApplyButtonEnabled());
	TestEqual(TEXT("T-ENG-11 Apply state == Disabled"), static_cast<uint8>(Modal->GetApplyControlState()), static_cast<uint8>(EMurimControlState::Disabled));
	TestFalse(TEXT("T-ENG-11 Resolution disabled in Borderless Windowed"), Modal->IsResolutionDropdownEnabled());
	TestEqual(TEXT("T-ENG-11 Resolution state == Disabled"), static_cast<uint8>(Modal->GetResolutionControlState()), static_cast<uint8>(EMurimControlState::Disabled));

	// Pending display edits enable Resolution (Windowed) and Apply
	Modal->SetPendingWindowMode(EMurimWindowModeOption::Windowed);
	TestTrue(TEXT("T-ENG-11 Resolution enabled in Windowed"), Modal->IsResolutionDropdownEnabled());
	TestTrue(TEXT("T-ENG-11 Apply enabled on pending WindowMode change"), Modal->IsApplyButtonEnabled());

	Modal->SetPendingResolution(1600, 900);
	Modal->SetPendingVSync(false);
	Modal->ClickApplyDisplay();
	TestFalse(TEXT("T-ENG-11 Apply re-disables after Apply clicked"), Modal->IsApplyButtonEnabled());
	TestEqual(TEXT("T-ENG-11 Applied Windowed mode"), static_cast<uint8>(Settings->GetWindowMode()), static_cast<uint8>(EMurimWindowModeOption::Windowed));
	TestEqual(TEXT("T-ENG-11 Applied Width == 1600"), Settings->GetResolutionWidth(), 1600);
	TestFalse(TEXT("T-ENG-11 Applied VSync == false"), Settings->IsVSyncEnabled());

	// Immediate Camera edits + Controls Reference tab
	Modal->SelectTab(EMurimSettingsTab::Camera);
	TestEqual(TEXT("T-ENG-11 Camera tab Selected"), static_cast<uint8>(Modal->GetTabControlState(EMurimSettingsTab::Camera)), static_cast<uint8>(EMurimControlState::Selected));
	TestEqual(TEXT("T-ENG-11 Display tab Idle"), static_cast<uint8>(Modal->GetTabControlState(EMurimSettingsTab::Display)), static_cast<uint8>(EMurimControlState::Idle));

	Modal->SetScreenEdgePanning(false);
	Modal->SetCameraSensitivity(1.80f);
	TestFalse(TEXT("T-ENG-11 EdgePan applied immediately"), Settings->IsScreenEdgePanningEnabled());
	TestTrue(TEXT("T-ENG-11 Sensitivity applied immediately"), FMath::IsNearlyEqual(Settings->GetCameraSensitivity(), 1.80f, 1e-4f));

	Modal->SelectTab(EMurimSettingsTab::ControlsReference);
	TestEqual(TEXT("T-ENG-11 Controls Reference has 14 read-only rows"), Modal->GetControlsReferenceRowCount(), 14);
	if (const UMurimUIStyleHelper* ThemeHelper = Setup.UI->GetStyleHelper())
	{
		const FMargin& KeycapMargin = ThemeHelper->GetTheme().KeycapBadgeMargin;
		TestTrue(TEXT("T-ENG-11 UIThemeConfig KeycapBadgeMargin == 0.10"),
			FMath::IsNearlyEqual(KeycapMargin.Left, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(KeycapMargin.Top, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(KeycapMargin.Right, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(KeycapMargin.Bottom, 0.10f, 1e-4f));
	}
	if (const UBorder* FirstBadge = Cast<UBorder>(Modal->WidgetTree->FindWidget(TEXT("CtrlBadge_0"))))
	{
		const FMargin& BadgeMargin = FirstBadge->Background.Margin;
		TestTrue(TEXT("T-ENG-11 KeycapBadge 9-slice Margin == 0.10"),
			FMath::IsNearlyEqual(BadgeMargin.Left, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(BadgeMargin.Top, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(BadgeMargin.Right, 0.10f, 1e-4f)
			&& FMath::IsNearlyEqual(BadgeMargin.Bottom, 0.10f, 1e-4f));
		const FMargin BadgePadding = FirstBadge->GetPadding();
		TestTrue(TEXT("T-ENG-11 KeycapBadge padding == (14, 4)"),
			FMath::IsNearlyEqual(BadgePadding.Left, 14.0f, 0.1f)
			&& FMath::IsNearlyEqual(BadgePadding.Top, 4.0f, 0.1f)
			&& FMath::IsNearlyEqual(BadgePadding.Right, 14.0f, 0.1f)
			&& FMath::IsNearlyEqual(BadgePadding.Bottom, 4.0f, 0.1f));
	}
	if (const USizeBox* FirstBadgeSizer = Cast<USizeBox>(Modal->WidgetTree->FindWidget(TEXT("CtrlBadgeSizer_0"))))
	{
		TestTrue(TEXT("T-ENG-11 BadgeSizer == 228x32 for un-clipped keycap text"),
			FirstBadgeSizer->GetWidthOverride() >= 228.0f
			&& FirstBadgeSizer->GetMinDesiredWidth() >= 228.0f
			&& FMath::IsNearlyEqual(FirstBadgeSizer->GetHeightOverride(), 32.0f, 0.1f));
	}
	if (const USizeBox* FirstRowSizer = Cast<USizeBox>(Modal->WidgetTree->FindWidget(TEXT("CtrlRowSizer_0"))))
	{
		TestTrue(TEXT("T-ENG-11 ControlsRowSizer HeightOverride == 40"),
			FMath::IsNearlyEqual(FirstRowSizer->GetHeightOverride(), 40.0f, 0.1f));
	}

	// Esc from Title->Settings returns to TitleScreen
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-11 Esc returns to TitleScreen"), static_cast<uint8>(Setup.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::TitleScreen));

	// Open from Esc PauseMenu and return to PauseMenu
	Setup.GM->StartNewSession();
	Setup.GM->OpenPauseMenu();
	Setup.UI->GetPauseMenuWidget()->ClickSettings();
	TestEqual(TEXT("T-ENG-11 Opened from PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::SettingsModal));
	Setup.GM->HandleEscapePressed();
	TestEqual(TEXT("T-ENG-11 Esc returns to PauseMenu"), static_cast<uint8>(Setup.GM->GetSessionState()), static_cast<uint8>(EMurimGameSessionState::PauseMenu));

	// ART-014: 5 interactive states show distinct non-color border/marker differentiation across 6 control types
	UMurimUIStyleHelper* Helper = Setup.UI->GetStyleHelper();
	const FMurimControlVisualSpec IdleSpec = Helper->GetControlVisualSpec(EMurimControlState::Idle);
	const FMurimControlVisualSpec HoverSpec = Helper->GetControlVisualSpec(EMurimControlState::Hover);
	const FMurimControlVisualSpec PressSpec = Helper->GetControlVisualSpec(EMurimControlState::Pressed);
	const FMurimControlVisualSpec SelSpec = Helper->GetControlVisualSpec(EMurimControlState::Selected);
	const FMurimControlVisualSpec DisSpec = Helper->GetControlVisualSpec(EMurimControlState::Disabled);
	TestTrue(TEXT("T-ENG-11 Hover differs non-color from Idle"), HoverSpec.NonColorMarker != IdleSpec.NonColorMarker && HoverSpec.BorderWidthPx > IdleSpec.BorderWidthPx);
	TestTrue(TEXT("T-ENG-11 Pressed differs non-color from Hover"), PressSpec.NonColorMarker != HoverSpec.NonColorMarker);
	TestTrue(TEXT("T-ENG-11 Selected differs non-color from Idle"), SelSpec.NonColorMarker != IdleSpec.NonColorMarker && SelSpec.BorderWidthPx > IdleSpec.BorderWidthPx);
	TestTrue(TEXT("T-ENG-11 Disabled differs non-color from Idle"), DisSpec.NonColorMarker != IdleSpec.NonColorMarker);
	TestTrue(TEXT("T-ENG-11 CompassButton supports Hover"), UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::CompassButton, EMurimControlState::Hover));
	TestFalse(TEXT("T-ENG-11 CompassButton excludes Selected"), UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::CompassButton, EMurimControlState::Selected));
	TestTrue(TEXT("T-ENG-11 Slider supports Pressed"), UMurimUIStyleHelper::IsStateApplicable(EMurimControlType::Slider, EMurimControlState::Pressed));

	// Single-frame 9-slice button check (OuterFrame uses FSlateNoResource & 0 padding; Button has >= 15 px horizontal padding)
	const FMurimInkButtonRefs& BackRefs = Modal->GetBackButtonRefs();
	TestNotNull(TEXT("T-ENG-11 Back OuterFrame valid"), BackRefs.OuterFrame.Get());
	TestNotNull(TEXT("T-ENG-11 Back Button valid"), BackRefs.Button.Get());
	if (BackRefs.OuterFrame && BackRefs.Button)
	{
		TestEqual(TEXT("T-ENG-11 OuterFrame brush is NoDrawType"), static_cast<uint8>(BackRefs.OuterFrame->Background.DrawAs), static_cast<uint8>(ESlateBrushDrawType::NoDrawType));
		TestTrue(TEXT("T-ENG-11 OuterFrame padding == 0"), BackRefs.OuterFrame->GetPadding() == FMargin(0.0f));
		TestTrue(TEXT("T-ENG-11 Button NormalPadding horizontal >= 15 px"), BackRefs.Button->GetStyle().NormalPadding.Left >= 15.0f && BackRefs.Button->GetStyle().NormalPadding.Right >= 15.0f);
	}

#if !UE_BUILD_SHIPPING
	// PT-13 inspection hooks verification
	FMurimPlaytestStep TabStep;
	TabStep.Op = TEXT("ui_select_settings_tab");
	TabStep.TabName = TEXT("Controls Reference");
	TestTrue(TEXT("T-ENG-11 ui_select_settings_tab Controls Reference"), Setup.UI->HandlePlaytestUiStep(TabStep));
	TestEqual(TEXT("T-ENG-11 Settings tab switched to ControlsReference"), static_cast<uint8>(Modal->GetActiveTab()), static_cast<uint8>(EMurimSettingsTab::ControlsReference));

	TabStep.TabName = TEXT("Camera");
	TestTrue(TEXT("T-ENG-11 ui_select_settings_tab Camera"), Setup.UI->HandlePlaytestUiStep(TabStep));
	TestEqual(TEXT("T-ENG-11 Settings tab switched to Camera"), static_cast<uint8>(Modal->GetActiveTab()), static_cast<uint8>(EMurimSettingsTab::Camera));

	const TCHAR* CtrlNames[] = {TEXT("ActionButton"), TEXT("ClockToggle"), TEXT("CompassButton"), TEXT("CheckboxToggle"), TEXT("Dropdown"), TEXT("Slider")};
	const TCHAR* StateNames[] = {TEXT("Idle"), TEXT("Hover"), TEXT("Pressed"), TEXT("Selected"), TEXT("Disabled")};
	for (int32 CIdx = 0; CIdx < 6; ++CIdx)
	{
		for (int32 SIdx = 0; SIdx < 5; ++SIdx)
		{
			FMurimPlaytestStep CtrlStep;
			CtrlStep.Op = TEXT("ui_set_control_preview_state");
			CtrlStep.ControlType = CtrlNames[CIdx];
			CtrlStep.StateName = StateNames[SIdx];
			TestTrue(TEXT("T-ENG-11 ui_set_control_preview_state succeeded"), Setup.UI->HandlePlaytestUiStep(CtrlStep));
			TestEqual(TEXT("T-ENG-11 Previewed state matches"),
				static_cast<uint8>(Setup.UI->GetPreviewedControlState(static_cast<EMurimControlType>(CIdx))),
				static_cast<uint8>(SIdx));
			if (CIdx == static_cast<int32>(EMurimControlType::CheckboxToggle))
			{
				const FString ExpectedLabel = (SIdx == static_cast<int32>(EMurimControlState::Selected)) ? TEXT("ON") : TEXT("OFF");
				TestEqual(TEXT("T-ENG-11 Checkbox preview VSync label matches checked state"), Modal->GetVSyncStatusText(), ExpectedLabel);
				TestEqual(TEXT("T-ENG-11 Checkbox preview EdgePan label matches checked state"), Modal->GetEdgePanStatusText(), ExpectedLabel);
			}
		}
	}

	FMurimPlaytestStep CursorStep;
	CursorStep.Op = TEXT("ui_show_cursor_preview");
	CursorStep.CursorState = TEXT("CameraDrag");
	CursorStep.X = 640.0;
	CursorStep.Y = 360.0;
	TestTrue(TEXT("T-ENG-11 ui_show_cursor_preview CameraDrag"), Setup.UI->HandlePlaytestUiStep(CursorStep));
	TestTrue(TEXT("T-ENG-11 Cursor preview visible"), Setup.UI->IsCursorPreviewVisible());
	TestEqual(TEXT("T-ENG-11 Cursor preview state CameraDrag"), static_cast<uint8>(Setup.UI->GetPreviewedCursorState()), static_cast<uint8>(EMurimCursorVisualState::CameraDrag));

	CursorStep.CursorState = TEXT("Hide");
	TestTrue(TEXT("T-ENG-11 ui_show_cursor_preview Hide"), Setup.UI->HandlePlaytestUiStep(CursorStep));
	TestFalse(TEXT("T-ENG-11 Cursor preview hidden"), Setup.UI->IsCursorPreviewVisible());
#endif

	IFileManager::Get().Delete(*TempIni, false, true);
	return true;
}
