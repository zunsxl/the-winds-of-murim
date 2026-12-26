#if WITH_DEV_AUTOMATION_TESTS

#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimGameMode.h"
#include "EnhancedInputSubsystems.h"
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "InputMappingContext.h"
#include "Misc/AutomationTest.h"
#include "MurimConfigValidator.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

namespace
{
constexpr EAutomationTestFlags GMurimHeroSessionFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter;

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
		// Play has to begin: only then does the world list the controller, and only then does it build its keys.
		Scope.World->InitializeActorsForPlay(FURL());
		Scope.World->BeginPlay();
		Mode = Scope.World->GetAuthGameMode<AMurimGameMode>();
	}
	bool IsReady() const { return Mode && Controller && Mode->GetGhostCamera(); }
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
	return !HasAnyErrors();
}

// T-ENG-55: hero keys reach the hero through the controller, and nothing gets through while a menu is open.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimHeroInputTest, "MurimGame.Runtime.Hero.T_ENG_55_ControllerIntent",
                                 GMurimHeroSessionFlags)
bool FMurimHeroInputTest::RunTest(const FString& Parameters)
{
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
		for (const FKey& Key : {EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::Mouse2D, EKeys::LeftShift, EKeys::LeftAlt,
		                        EKeys::SpaceBar, EKeys::E, EKeys::Q, EKeys::Home, EKeys::Escape})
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
	return !HasAnyErrors();
}

#endif
