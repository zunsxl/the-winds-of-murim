#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/CameraTypes.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Components/Widget.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimGameMode.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/DamageType.h"
#include "HAL/FileManager.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "InputMappingContext.h"
#include "Misc/AutomationTest.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Guid.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Misc/ScopeExit.h"
#include "MurimConfigValidator.h"
#include "Settings/MurimUserSettings.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "UI/MurimReticlePromptWidget.h"
#include "UI/MurimUISubsystem.h"
#include "World/MurimDoorActor.h"
#include "World/MurimDoorRegistrySubsystem.h"

namespace
{
constexpr EAutomationTestFlags GMurimHeroSessionFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;

struct FHeroSession
{
	FMurimScopedTestWorld Scope{false, AMurimGameMode::StaticClass()};
	AMurimGameMode* Mode = nullptr;
	AMurimPlayerController* Controller = nullptr;

	FHeroSession()
	{
		if (!Scope.World)
		{
			return;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Controller = Scope.World->SpawnActor<AMurimPlayerController>(
		    AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		// There is no player here. Without this the engine takes the hero for somebody else's and never moves the body.
		Controller->SetAsLocalPlayerController();
		// Play has to begin: only then does the world list the controller, and only then does it build its keys.
		Scope.World->InitializeActorsForPlay(FURL());
		Scope.World->BeginPlay();
		Mode = Scope.World->GetAuthGameMode<AMurimGameMode>();
	}
	bool IsReady() const
	{
		return Mode && Controller && Mode->GetGhostCamera();
	}
};
} // namespace

// T-ENG-53: the shipped hero data loads, matches the compiled defaults and rejects values outside the baselines.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroConfigTest, "MurimGame.Runtime.Hero.T_ENG_53_ShippedConfig",
                                 GMurimHeroSessionFlags)
bool FMurimHeroConfigTest::RunTest(const FString& Parameters)
{
	FMurimHeroMovementConfig Movement;
	FMurimHeroCameraConfig Camera;
	TestTrue(TEXT("HeroMovement.json loads"), UMurimConfigFileLoader::LoadHeroMovementConfig(Movement));
	TestTrue(TEXT("HeroCamera.json loads"), UMurimConfigFileLoader::LoadHeroCameraConfig(Camera));
	const FMurimHeroMovementConfig MovementDefaults;
	TestEqual(TEXT("Sprint speed"), Movement.SprintSpeedCmPerSec, MovementDefaults.SprintSpeedCmPerSec);
	TestEqual(TEXT("Step height"), Movement.MaxStepHeightCm, MovementDefaults.MaxStepHeightCm);
	TestEqual(TEXT("Resting distance"), Camera.Explore.DistanceCm, 350.0);
	TestEqual(TEXT("Lens"), Camera.FovDeg, 75.0);

	Movement.MaxStepHeightCm = 60.0;
	TestFalse(TEXT("A step over 45 cm is refused"), MurimConfigValidator::ValidateHeroMovementConfig(Movement).bValid);
	TestEqual(TEXT("A refused file falls back whole"), Movement.MaxStepHeightCm, MovementDefaults.MaxStepHeightCm);
	Camera.Sprint.DistanceCm = 550.0;
	TestFalse(TEXT("Distance and trailing may not pass 6 m"),
	          MurimConfigValidator::ValidateHeroCameraConfig(Camera).bValid);
	return !HasAnyErrors();
}

// T-ENG-54: a session hands view, body and keys to the hero, freezes for menus and gives the view back at the title.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSessionTest, "MurimGame.Runtime.Hero.T_ENG_54_SessionAndPlayMode",
                                 GMurimHeroSessionFlags)
bool FMurimHeroSessionTest::RunTest(const FString& Parameters)
{
	FHeroSession Session;
	if (!TestTrue(TEXT("World, mode and controller"), Session.IsReady()))
	{
		return false;
	}
	AMurimGameMode& Mode = *Session.Mode;
	AMurimPlayerController& Controller = *Session.Controller;

	FString FirstMap;
	GConfig->GetString(TEXT("/Script/EngineSettings.GameMapsSettings"), TEXT("GameDefaultMap"), FirstMap, GEngineIni);
	TestTrue(TEXT("The game starts on a map with the hero"),
	         AMurimGameMode::GetPlayModeForMap(FPackageName::ObjectPathToPackageName(FirstMap)) ==
	             EMurimPlayMode::Hero);

	Mode.StartNewSession();
	TestTrue(TEXT("A map other than the city keeps the free camera"), Mode.GetPlayMode() == EMurimPlayMode::Inspection);
	TestNull(TEXT("and spawns no hero"), Mode.GetHero());
	Mode.ReturnToTitle();

	Mode.SetPlayMode(EMurimPlayMode::Hero);
	TestFalse(TEXT("The title keeps its own view"), Mode.IsHeroActive());
	Mode.StartNewSession();
	AMurimHeroCharacter* Hero = Mode.GetHero();
	if (!TestNotNull(TEXT("The hero is spawned"), Hero))
	{
		return false;
	}
	TestTrue(TEXT("The hero is active"), Mode.IsHeroActive());
	const FVector FirstStart = Hero->GetActorLocation();
	TestTrue(TEXT("The controller holds the hero"), Controller.GetControlledHero() == Hero);
	TestTrue(TEXT("The view is the hero"), Controller.GetViewTarget() == Hero);
	FMurimViewPose View;
	TestTrue(TEXT("The view pose exists"), Mode.GetViewPose(View));
	TestTrue(TEXT("Lens and body are apart"), FVector::Dist(View.LensCm, View.BodyCm) > 50.0);

	Mode.OpenPauseMenu();
	TestEqual(TEXT("A menu freezes the hero"), Hero->CustomTimeDilation, 0.0f);
	Mode.ClosePauseMenu();
	TestEqual(TEXT("Closing it lets the hero go on"), Hero->CustomTimeDilation, 1.0f);

	Mode.TogglePlayMode();
	TestTrue(TEXT("The free camera takes over"), Controller.GetViewTarget() == Mode.GetGhostCamera());
	TestTrue(TEXT("The hero is hidden"), Hero->IsHidden());
	Mode.TogglePlayMode();
	TestTrue(TEXT("and gives back"), Controller.GetViewTarget() == Hero && !Hero->IsHidden());

	Mode.ReturnToTitle();
	TestFalse(TEXT("The title lets go of the hero"), Mode.IsHeroActive());
	TestTrue(TEXT("and shows the harbour"), Controller.GetViewTarget() == Mode.GetGhostCamera());
	Mode.OpenSettingsModal(EMurimModalCaller::TitleScreen);
	TestFalse(TEXT("Settings opened from the title leave the hero alone"), Mode.IsHeroActive());
	TestTrue(TEXT("and keep the harbour"), Controller.GetViewTarget() == Mode.GetGhostCamera() && Hero->IsHidden());
	Mode.CloseSettingsModal();

	Hero->SetActorLocation(FVector(1234.0, 0.0, 5000.0));
	Mode.StartNewSession();
	TestTrue(TEXT("The next session has the hero again"), Mode.IsHeroActive() && Mode.GetHero() == Hero);
	TestTrue(TEXT("at the same start"), Hero->GetActorLocation().Equals(FirstStart, 1.0));
	return !HasAnyErrors();
}

// T-ENG-54: the hero aims at nothing yet, so the whole idle mark is gone. A door in reach and the free camera show it.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroReticleTest, "MurimGame.Runtime.Hero.T_ENG_54_ReticleHiddenForHero",
                                 GMurimHeroSessionFlags)
bool FMurimHeroReticleTest::RunTest(const FString& Parameters)
{
	FHeroSession Session;
	UMurimUISubsystem* UI = Session.IsReady() ? Session.Scope.World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	if (!TestNotNull(TEXT("World, mode, controller and UI"), UI))
	{
		return false;
	}
	UI->EnsureUiInitialized();
	UMurimReticlePromptWidget* Reticle = UI->GetReticlePromptWidget();
	if (!TestTrue(TEXT("The reticle is built"), Reticle && Reticle->WidgetTree))
	{
		return false;
	}
	const auto CountShownParts = [Reticle]()
	{
		int32 Shown = 0;
		for (const TCHAR* Name : {TEXT("ReticleContrastHalo"), TEXT("ReticleImage"), TEXT("ReticleFallbackSymbol")})
		{
			const UWidget* Part = Reticle->WidgetTree->FindWidget(FName(Name));
			Shown += Part && Part->GetVisibility() != ESlateVisibility::Collapsed ? 1 : 0;
		}
		return Shown;
	};
	AMurimGameMode& Mode = *Session.Mode;
	Mode.StartNewSession();
	Reticle->SyncFromWorld();
	TestEqual(TEXT("The free camera has its mark on its halo"), CountShownParts(), 2);

	Mode.SetPlayMode(EMurimPlayMode::Hero);
	if (!TestTrue(TEXT("The hero is active"), Mode.IsHeroActive()))
	{
		return false;
	}
	Reticle->SyncFromWorld();
	TestEqual(TEXT("Nothing of the idle mark is left for the hero"), CountShownParts(), 0);
	FMurimDoorTargetInfo Door;
	Door.bHasTarget = true;
	Reticle->SetDoorTargetInfo(Door);
	TestEqual(TEXT("A door in reach brings the mark back"), CountShownParts(), 2);

	Mode.SetPlayMode(EMurimPlayMode::Inspection);
	Reticle->SyncFromWorld();
	TestEqual(TEXT("The free camera has its idle mark again"), CountShownParts(), 2);
	return !HasAnyErrors();
}

// T-ENG-55: hero keys reach the hero through the controller, and nothing gets through while a menu is open.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroInputTest, "MurimGame.Runtime.Hero.T_ENG_55_ControllerIntent",
                                 GMurimHeroSessionFlags)
bool FMurimHeroInputTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	FHeroSession Session;
	if (!TestTrue(TEXT("World, mode and controller"), Session.IsReady()))
	{
		return false;
	}
	AMurimGameMode& Mode = *Session.Mode;
	AMurimPlayerController& Controller = *Session.Controller;
	Mode.SetPlayMode(EMurimPlayMode::Hero);
	Mode.StartNewSession();
	AMurimHeroCharacter* Hero = Mode.GetHero();
	if (!TestNotNull(TEXT("The hero is spawned"), Hero))
	{
		return false;
	}

	const UInputMappingContext* Keys = Controller.GetHeroMappingContext();
	if (TestNotNull(TEXT("The hero has its own keys"), Keys))
	{
		const auto Mapped = [Keys](const FKey& Key)
		{
			return Keys->GetMappings().ContainsByPredicate([&Key](const FEnhancedActionKeyMapping& Row)
			                                               { return Row.Key == Key; });
		};
		for (const FKey& Key : {EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::Mouse2D, EKeys::LeftShift,
		                        EKeys::LeftAlt, EKeys::SpaceBar, EKeys::E, EKeys::Q, EKeys::Home, EKeys::Escape})
		{
			TestTrue(*FString::Printf(TEXT("%s is mapped"), *Key.ToString()), Mapped(Key));
		}
		TestFalse(TEXT("C does not fly the hero down"), Mapped(EKeys::C));
	}

	const double YawBefore = Hero->GetHeroCamera()->GetInputYawDeg();
	Controller.InjectSyntheticMouseLook(FVector2D(100.0, 0.0));
	Controller.PlayerTick(1.0f / 60.0f);
	TestTrue(TEXT("Look input counts in the frame it arrives"),
	         FMath::IsNearlyEqual(Hero->GetHeroCamera()->GetInputYawDeg() - YawBefore, 14.0, 0.01));

	Mode.OpenPauseMenu();
	const double YawInMenu = Hero->GetHeroCamera()->GetInputYawDeg();
	Controller.InjectSyntheticMouseLook(FVector2D(100.0, 0.0));
	Controller.PlayerTick(1.0f / 60.0f);
	TestEqual(TEXT("A menu blocks look input"), Hero->GetHeroCamera()->GetInputYawDeg(), YawInMenu);
	Mode.ClosePauseMenu();

	Controller.InjectHeroWalkKey(true);
	TestFalse(TEXT("Alt going down does not walk yet"), Controller.IsWalkToggled());
	Controller.InjectHeroWalkKey(false);
	TestTrue(TEXT("Alt coming up does"), Controller.IsWalkToggled());
	Controller.InjectHeroWalkKey(true);
	Controller.SimulateApplicationFocusChanged(false); // Alt+Tab
	Controller.SimulateApplicationFocusChanged(true);
	Mode.ClosePauseMenu();
	Controller.InjectHeroWalkKey(false);
	TestTrue(TEXT("Alt+Tab and a menu keep the walk"), Controller.IsWalkToggled());
	Controller.InjectHeroWalkToggle();
	TestFalse(TEXT("A second Alt jogs again"), Controller.IsWalkToggled());

	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (TestNotNull(TEXT("Settings"), Settings))
	{
		const FString TempIni = FPaths::ProjectSavedDir() / TEXT("Automation/T_ENG_55.ini");
		const FMurimHeroUserSettings Before = Settings->GetHeroUserSettings();
		FMurimHeroUserSettings Toggled = Before;
		Toggled.bSprintToggle = true;
		Settings->SetHeroUserSettings(Toggled, TempIni);
		const auto TapShift = [&Controller]()
		{
			Controller.InjectHeroSprint(true);
			Controller.InjectHeroSprint(false);
		};
		const auto Hold = [&Controller](int32 Forward)
		{
			Controller.InjectHeroMove(Forward, 0);
			Controller.PlayerTick(1.0f / 60.0f);
		};
		// The body has not moved yet, so it is at rest whenever no key is held.
		TapShift();
		Hold(0);
		TestTrue(TEXT("Shift before the first step is kept"), Controller.IsSprintToggled());
		Hold(1);
		Hold(0);
		TestFalse(TEXT("Coming to a stand ends the sprint"), Controller.IsSprintToggled());

		TapShift();
		Hold(1);
		for (int32 Frame = 0; Frame < 10; ++Frame)
		{
			++GFrameCounter; // Without this the engine takes every later tick for the first one and skips it
			Session.Scope.World->Tick(LEVELTICK_All, 1.0f / 60.0f);
		}
		TestTrue(TEXT("The body is moving"), Hero->GetMotion().Phase != EMurimHeroPhase::Idle);
		Hold(0);
		Hold(-1);
		TestTrue(TEXT("Turning back with a frame between the keys keeps the sprint"), Controller.IsSprintToggled());
		Settings->SetHeroUserSettings(Before, TempIni);
		if (GConfig)
		{
			GConfig->UnloadFile(TempIni);
		}
		IFileManager::Get().Delete(*TempIni, false, true);
	}
	Mode.ReturnToTitle();
	TestFalse(TEXT("The title ends walk and sprint"), Controller.IsWalkToggled() || Controller.IsSprintToggled());
	return !HasAnyErrors();
}

// T-ENG-54 / T-ENG-55: Hero preload asset paths, FellOutOfWorld rescue, InteractWithDoor, GetCameraView, and PassTime
// freeze/unfreeze + controller jump/shoulder/return-home routing.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroSessionEdgesTest, "MurimGame.Runtime.Hero.T_ENG_54_HeroSessionEdges",
                                 GMurimHeroSessionFlags)
bool FMurimHeroSessionEdgesTest::RunTest(const FString& Parameters)
{
	FMurimScopedSettingsAndCvarGuard SettingsGuard;
	const FString TempIni = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("Automation"),
	                                        FString::Printf(TEXT("HeroEdges_%s.ini"), *FGuid::NewGuid().ToString()));
#if !UE_BUILD_SHIPPING
	UMurimUserSettings::SetPlaytestIniOverrideForTest(TempIni);
#endif
	ON_SCOPE_EXIT
	{
#if !UE_BUILD_SHIPPING
		UMurimUserSettings::ClearPlaytestIniOverrideForTest();
#endif
		if (GConfig)
		{
			GConfig->UnloadFile(TempIni);
		}
		IFileManager::Get().Delete(*TempIni, false, true);
	};

	FHeroSession Session;
	if (!TestTrue(TEXT("Hero edges session ready"), Session.IsReady()))
	{
		return false;
	}
	AMurimGameMode& Mode = *Session.Mode;
	AMurimPlayerController& Controller = *Session.Controller;

	TArray<FSoftObjectPath> PreloadPaths;
	AMurimHeroCharacter::CollectPreloadAssetPaths(PreloadPaths);
	TestTrue(TEXT("CollectPreloadAssetPaths returns HuaYan assets"), !PreloadPaths.IsEmpty());

	const FMurimVec3 StartFeet = FMurimHeroMovementConfig{}.StartFeetCm;
	AActor* Floor = Session.Scope.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Floor);
	Slab->SetBoxExtent(FVector(3000.0, 3000.0, 50.0));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Floor->SetRootComponent(Slab);
	Slab->RegisterComponent();
	Floor->SetActorLocation(FVector(StartFeet.X, StartFeet.Y, StartFeet.Z - 50.0));

	Mode.SetPlayMode(EMurimPlayMode::Hero);
	Mode.StartNewSession();
	AMurimHeroCharacter* Hero = Mode.GetHero();
	if (!TestNotNull(TEXT("Hero spawned"), Hero))
	{
		return false;
	}

	// Idempotent SetPlayMode and PassTime modal freeze/unfreeze.
	Mode.SetPlayMode(EMurimPlayMode::Hero);
	Mode.OpenPassTimeModal();
	TestEqual(TEXT("PassTimeModal freezes hero"), Hero->CustomTimeDilation, 0.0f);
	Mode.ClosePassTimeModal();
	TestEqual(TEXT("Closing PassTimeModal unfreezes hero"), Hero->CustomTimeDilation, 1.0f);

	// GetCameraView populates FMinimalViewInfo cleanly.
	FMinimalViewInfo CamView;
	Hero->GetHeroCamera()->GetCameraView(1.0f / 60.0f, CamView);
	TestTrue(TEXT("Hero GetCameraView reports valid FOV"), CamView.FOV >= 60.0f && CamView.FOV <= 100.0f);

	// Controller jump, shoulder swap, and ReturnHome while hero is active.
	Controller.InjectHeroJump();
	Controller.InjectHeroShoulderSwap();
	Controller.PlayerTick(1.0f / 60.0f);
	Hero->SetActorLocation(FVector(StartFeet.X + 400.0, StartFeet.Y, StartFeet.Z + 100.0));
	Controller.TriggerReturnHome();
	TestTrue(TEXT("TriggerReturnHome returns hero near start XY"),
	         FVector::Dist2D(Hero->GetFeetCm(), FVector(StartFeet.X, StartFeet.Y, StartFeet.Z)) < 50.0);

	// FellOutOfWorld rescues hero instead of destroying the actor.
	const int32 RescuesBefore = Hero->GetRescueCount();
	Hero->FellOutOfWorld(*GetDefault<UDamageType>());
	TestTrue(TEXT("Hero remains valid after FellOutOfWorld"), IsValid(Hero));
	TestEqual(TEXT("FellOutOfWorld incremented rescue count"), Hero->GetRescueCount(), RescuesBefore + 1);

	// Hero InteractWithDoor: false when no door, true when door placed directly ahead within reach.
	TestFalse(TEXT("InteractWithDoor returns false without nearby door"), Controller.TriggerInteractDoor());
	const FVector HeroFeet = Hero->GetFeetCm();
	const FVector Forward = FRotator(0.0, Hero->GetMotion().FacingYawDeg, 0.0).Vector();
	AMurimDoorActor* Door = Session.Scope.World->SpawnActor<AMurimDoorActor>();
	FMurimDoorInstanceSpec DoorSpec;
	DoorSpec.DoorId = TEXT("Hero_Door_01");
	DoorSpec.BuildingId = TEXT("Hero_Bld");
	DoorSpec.Variant = EMurimDoorVariant::SingleHinged;
	const FVector Right(-Forward.Y, Forward.X, 0.0);
	DoorSpec.LocationCm = HeroFeet + Forward * 120.0 - Right * 85.0;
	DoorSpec.YawDeg = static_cast<float>(Right.Rotation().Yaw);
	Door->InitializeFromSpec(DoorSpec);
	// Shift hero slightly (> PoseDirtyMoveCm) so RefreshDoorTarget re-traces after spawning the door.
	Hero->AddActorWorldOffset(Forward * 10.0);
	for (int32 Frame = 0; Frame < 4; ++Frame)
	{
		++GFrameCounter;
		Session.Scope.World->Tick(LEVELTICK_All, 1.0f / 60.0f);
	}
	TestTrue(TEXT("Hero detects door target ahead"), Hero->GetDoorTargetInfo().bHasTarget);
	TestTrue(TEXT("TriggerInteractDoor opens door in front of hero"), Controller.TriggerInteractDoor());
	TestEqual(TEXT("Door target state switched to Open"),
	          static_cast<uint8>(Door->GetDoorModel().GetTargetState()),
	          static_cast<uint8>(EMurimDoorTargetState::Open));

	return !HasAnyErrors();
}

#if !UE_BUILD_SHIPPING
namespace
{
/** Runs the steps to their end, with one world tick after each hook tick as in the game. True when all of them passed. */
bool RunHookSteps(FAutomationTestBase& Test, const FHeroSession& Session, const FString& Steps)
{
	const UGameInstance* Game = Session.Scope.World->GetGameInstance();
	UMurimPlaytestHookSubsystem* Hooks = Game ? Game->GetSubsystem<UMurimPlaytestHookSubsystem>() : nullptr;
	const FString Path = FPaths::ProjectSavedDir() / TEXT("Automation/T_ENG_56.json");
	const FString Body = FString::Printf(
	    TEXT("{\"schemaVersion\":1,\"id\":\"T-ENG-56\",\"kind\":\"Assert\",\"steps\":[%s]}"), *Steps);
	if (!Test.TestNotNull(TEXT("Playtest hook"), Hooks) || !FFileHelper::SaveStringToFile(Body, *Path))
	{
		return false;
	}
	const bool bLoaded = Hooks->LoadPlaytestScriptFromFile(Path);
	IFileManager::Get().Delete(*Path);
	constexpr float Dt = 1.0f / 60.0f;
	for (int32 Frame = 0; Frame < 300 && Hooks->IsScriptRunning(); ++Frame)
	{
		Hooks->Tick(Dt);
		Session.Controller->PlayerTick(Dt);
		++GFrameCounter; // Without this the engine takes every later tick for the first one and skips it
		Session.Scope.World->Tick(LEVELTICK_All, Dt);
	}
	return bLoaded && !Hooks->IsScriptRunning() && Hooks->DidScriptPass();
}
} // namespace

// T-ENG-56: a playtest script can hand the session to the hero, steer by the same keys and look, and give it back.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroPlaytestHookTest, "MurimGame.Runtime.Hero.T_ENG_56_PlaytestHook",
                                 GMurimHeroSessionFlags)
bool FMurimHeroPlaytestHookTest::RunTest(const FString& Parameters)
{
	FHeroSession Session;
	if (!TestTrue(TEXT("World, mode and controller"), Session.IsReady()))
	{
		return false;
	}
	const AMurimGameMode& Mode = *Session.Mode;
	const AMurimPlayerController& Controller = *Session.Controller;
	const FMurimVec3 StartFeet = FMurimHeroMovementConfig{}.StartFeetCm;
	AActor* Ground = Session.Scope.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Ground);
	Slab->SetBoxExtent(FVector(3000.0, 3000.0, 50.0));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Ground->SetRootComponent(Slab);
	Slab->RegisterComponent();
	Ground->SetActorLocation(FVector(StartFeet.X, StartFeet.Y, StartFeet.Z - 50.0));

	TestFalse(TEXT("The title has no hero to control"),
	          RunHookSteps(*this, Session, TEXT("{\"op\":\"set_play_mode\",\"target\":\"hero\"}")));
	TestTrue(TEXT("A session still starts with the free camera"),
	         RunHookSteps(*this, Session, TEXT("{\"op\":\"start_session\"}")));
	TestFalse(TEXT("and without the hero"), Mode.IsHeroActive());
	TestFalse(TEXT("An unknown mode fails"),
	          RunHookSteps(*this, Session, TEXT("{\"op\":\"set_play_mode\",\"target\":\"horse\"}")));

	TestTrue(TEXT("The script takes the hero"),
	         RunHookSteps(*this, Session, TEXT("{\"op\":\"set_play_mode\",\"target\":\"hero\"}")));
	const AMurimHeroCharacter* Hero = Mode.GetHero();
	if (!TestTrue(TEXT("The controller holds the hero"), Hero && Controller.GetControlledHero() == Hero))
	{
		return false;
	}
	const double YawBefore = Hero->GetHeroCamera()->GetInputYawDeg();
	const FVector Start = Hero->GetActorLocation();
	TestTrue(TEXT("Keys and look reach the hero"),
	         RunHookSteps(*this, Session,
	                      TEXT("{\"op\":\"inject_look\",\"x\":100,\"y\":0},{\"op\":\"inject_key\",\"forward\":1,\"alt\":true},"
	                           "{\"op\":\"wait_frames\",\"frames\":60}")));
	TestTrue(TEXT("The look turned the view"),
	         FMath::IsNearlyEqual(Hero->GetHeroCamera()->GetInputYawDeg() - YawBefore, 14.0, 0.01));
	TestTrue(TEXT("The hero moved"), FVector::Dist2D(Start, Hero->GetActorLocation()) > 50.0);
	TestTrue(TEXT("on the ground"), Hero->GetMotion().bGrounded && Hero->GetRescueCount() == 0);
	TestTrue(TEXT("alt asks for the walk"), Controller.IsWalkToggled());
	RunHookSteps(*this, Session, TEXT("{\"op\":\"inject_key\",\"forward\":1}"));
	TestFalse(TEXT("and without it the hero jogs"), Controller.IsWalkToggled());

	TestTrue(TEXT("The script gives the view back"),
	         RunHookSteps(*this, Session, TEXT("{\"op\":\"set_play_mode\",\"target\":\"inspection\"}")));
	TestTrue(TEXT("to the free camera"), Controller.GetViewTarget() == Mode.GetGhostCamera() && !Mode.IsHeroActive());
	return !HasAnyErrors();
}
#endif

#endif
