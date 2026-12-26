#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "Misc/AutomationTest.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"
#include "World/MurimDoorActor.h"

#if WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING

namespace
{
constexpr EAutomationTestFlags GMurimCameraTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter;

AActor* SpawnWallBlocker(UWorld* World, const FVector& CenterCm, const FVector& ExtentCm)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* Wall = World->SpawnActor<AActor>(AActor::StaticClass(), CenterCm, FRotator::ZeroRotator, Params);
	UBoxComponent* Box = NewObject<UBoxComponent>(Wall, TEXT("WallBox"));
	Box->SetBoxExtent(ExtentCm);
	Box->SetCollisionProfileName(TEXT("BlockAll"));
	Box->SetCollisionResponseToChannel(ECC_MurimGhostCamera, ECR_Block);
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Box->RegisterComponent();
	Wall->SetRootComponent(Box);
	Wall->SetActorLocation(CenterCm);
	return Wall;
}
} // namespace

// T-ENG-01: Ghost camera 28 cm sweep-and-slide against walls & closed doors plus water/sky/perimeter bounds.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimGhostCameraCollisionT01Test,
	"MurimGame.Runtime.T_ENG_01_GhostCameraCollisionAndBounds",
	GMurimCameraTestFlags)

bool FMurimGhostCameraCollisionT01Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimGhostCamera* GhostCam = World->SpawnActor<AMurimGhostCamera>(
	    AMurimGhostCamera::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	TestNotNull(TEXT("T-ENG-01 AMurimGhostCamera spawned"), GhostCam);
	if (!GhostCam)
	{
		return false;
	}

	// Solid East wall spanning X in [200, 260], Y in [-500, +500], Z in [0, 800]
	SpawnWallBlocker(World, FVector(230.0, 0.0, 400.0), FVector(30.0, 500.0, 400.0));

	GhostCam->SetCameraPoseForPlaytest(100.0, 0.0, 300.0, 0.0, 0.0);
	FMurimGhostCameraInput DiagInput;
	DiagInput.ForwardAxis = 1; // +X into wall
	DiagInput.RightAxis = 1;   // +Y parallel to wall (sweep-and-slide expected)
	DiagInput.MouseSensitivity = 1.0;
	DiagInput.SavedBaseFlightSpeedCmPerSec = 600.0;

	for (int32 Step = 0; Step < 20; ++Step)
	{
		GhostCam->StepCamera(0.05f, DiagInput);
	}
	const FMurimGhostCameraPose& WallPose = GhostCam->GetPose();
	TestTrue(TEXT("T-ENG-01 Ghost camera stopped cleanly outside wall face (X <= 173 cm)"),
	         WallPose.PositionCm.X <= 175.0);
	TestTrue(TEXT("T-ENG-01 Diagonal movement slid smoothly along wall (+Y > 150 cm)"),
	         WallPose.PositionCm.Y > 150.0);

	// Closed working door blocks ghost camera; opening lets ghost camera pass through doorway
	AMurimDoorActor* Door = World->SpawnActor<AMurimDoorActor>(
	    AMurimDoorActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	FMurimDoorInstanceSpec DoorSpec;
	DoorSpec.DoorId = TEXT("T01_Door");
	DoorSpec.Variant = EMurimDoorVariant::SingleHinged;
	DoorSpec.LocationCm = FVector(1000.0, 915.0, 200.0);
	DoorSpec.YawDeg = 90.0f; // Leaf runs along Y in [915, 1085], doorway faces +/-X
	DoorSpec.ClearOpeningCm = 170.0;
	DoorSpec.InitialState = EMurimDoorTargetState::Closed;
	Door->InitializeFromSpec(DoorSpec);

	GhostCam->SetCameraPoseForPlaytest(900.0, 1000.0, 320.0, 0.0, 0.0);
	FMurimGhostCameraInput ThruInput;
	ThruInput.ForwardAxis = 1; // +X toward closed door at X=1000
	ThruInput.MouseSensitivity = 1.0;
	ThruInput.SavedBaseFlightSpeedCmPerSec = 600.0;
	for (int32 Step = 0; Step < 20; ++Step)
	{
		GhostCam->StepCamera(0.05f, ThruInput);
	}
	TestTrue(TEXT("T-ENG-01 Closed door blocked ghost camera (X < 985)"), GhostCam->GetPose().PositionCm.X < 985.0);

	Door->ToggleDoor(GhostCam);
	for (int32 Step = 0; Step < 16; ++Step)
	{
		Door->StepDoor(0.05f, false, GhostCam, 18.0);
	}
	TestTrue(TEXT("T-ENG-01 Door reached Open state"), Door->GetDoorModel().IsFullyOpen());
	for (int32 Step = 0; Step < 20; ++Step)
	{
		GhostCam->StepCamera(0.05f, ThruInput);
	}
	TestTrue(TEXT("T-ENG-01 Opened door permits ghost camera fly-through (X > 1050)"),
	         GhostCam->GetPose().PositionCm.X > 1050.0);

	// Water floor (Z >= 95 cm) & Sky ceiling (Z <= 16000 cm)
	GhostCam->SetCameraPoseForPlaytest(0.0, 0.0, 110.0, 0.0, 0.0);
	FMurimGhostCameraInput DiveInput;
	DiveInput.UpAxis = -1;
	DiveInput.SavedBaseFlightSpeedCmPerSec = 1200.0;
	for (int32 Step = 0; Step < 40; ++Step)
	{
		GhostCam->StepCamera(0.05f, DiveInput);
	}
	TestTrue(TEXT("T-ENG-01 Water floor clamps Z >= 95 cm"),
	         GhostCam->GetPose().PositionCm.Z >= 95.0 && GhostCam->GetPose().PositionCm.Z <= 95.5);

	GhostCam->SetCameraPoseForPlaytest(0.0, 0.0, 15985.0, 0.0, 0.0);
	FMurimGhostCameraInput ClimbInput;
	ClimbInput.UpAxis = 1;
	ClimbInput.SavedBaseFlightSpeedCmPerSec = 1200.0;
	for (int32 Step = 0; Step < 40; ++Step)
	{
		GhostCam->StepCamera(0.05f, ClimbInput);
	}
	TestTrue(TEXT("T-ENG-01 Sky ceiling clamps Z <= 16000 cm"),
	         GhostCam->GetPose().PositionCm.Z <= 16000.0 && GhostCam->GetPose().PositionCm.Z >= 15999.5);

	// §2.3 Post-resolve penetration & bounds recheck: tight corner wedge with boosted long frames.
	SpawnWallBlocker(World, FVector(500.0, 230.0, 400.0), FVector(400.0, 30.0, 400.0));
	GhostCam->SetCameraPoseForPlaytest(150.0, 150.0, 300.0, 45.0, 0.0);
	FMurimGhostCameraInput CornerInput;
	CornerInput.ForwardAxis = 1;
	CornerInput.bShiftHeld = true;
	CornerInput.SavedBaseFlightSpeedCmPerSec = 1800.0;
	for (int32 Step = 0; Step < 15; ++Step)
	{
		GhostCam->StepCamera(0.10f, CornerInput);
	}
	const FMurimGhostCameraPose& CornerPose = GhostCam->GetPose();
	TestTrue(TEXT("T-ENG-01 Penetration recheck keeps camera outside corner walls (X <= 175, Y <= 175)"),
	         CornerPose.PositionCm.X <= 175.0 && CornerPose.PositionCm.Y <= 175.0);

	return !HasAnyErrors();
}

// T-ENG-35: A volume saved before the camera's channel had its name must not enclose the player in a solid.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimSavedChannelNamesT35Test,
	"MurimGame.Runtime.T_ENG_35_SavedChannelNames",
	GMurimCameraTestFlags)

bool FMurimSavedChannelNamesT35Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}

	// The PCG volumes of L_HomeValley hold these names on disk. Loading resolves them through the same engine call.
	FCollisionResponse Saved;
	Saved.SetResponsesArray({FResponseChannel(TEXT("GameTraceChannel3"), ECR_Ignore),
	                         FResponseChannel(TEXT("GameTraceChannel4"), ECR_Ignore)});
	TestEqual(TEXT("T-ENG-35 Saved ignore still reaches the ghost camera channel"),
	          static_cast<int32>(Saved.GetResponse(ECC_MurimGhostCamera)), static_cast<int32>(ECR_Ignore));
	TestEqual(TEXT("T-ENG-35 Saved ignore still reaches the door leaf channel"),
	          static_cast<int32>(Saved.GetResponse(ECC_MurimDoorLeaf)), static_cast<int32>(ECR_Ignore));
	TestEqual(TEXT("T-ENG-35 Channels that were not saved keep their default"),
	          static_cast<int32>(Saved.GetResponse(ECC_WorldStatic)), static_cast<int32>(ECR_Block));

	// As large as those volumes, so that no push out of it can end inside the flight bounds.
	AActor* Volume = SpawnWallBlocker(World, FVector(0.0, 0.0, 10000.0), FVector(122000.0, 122000.0, 26000.0));
	UBoxComponent* Box = Cast<UBoxComponent>(Volume->GetRootComponent());
	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimGhostCamera* GhostCam = World->SpawnActor<AMurimGhostCamera>(
	    AMurimGhostCamera::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	if (!TestNotNull(TEXT("T-ENG-35 Volume box"), Box) || !TestNotNull(TEXT("T-ENG-35 Ghost camera"), GhostCam))
	{
		return false;
	}
	FMurimGhostCameraInput Forward;
	Forward.ForwardAxis = 1;
	Forward.MouseSensitivity = 1.0;
	Forward.SavedBaseFlightSpeedCmPerSec = 600.0;
	auto FlyForward = [GhostCam, &Forward]()
	{
		GhostCam->SetCameraPoseForPlaytest(0.0, 0.0, 645.0, 0.0, 0.0);
		for (int32 Step = 0; Step < 20; ++Step)
		{
			GhostCam->StepCamera(0.05f, Forward);
		}
		return GhostCam->GetPose().PositionCm.X;
	};
	TestTrue(TEXT("T-ENG-35 A blocking volume of that size holds the player in place"), FMath::Abs(FlyForward()) < 1.0);
	Box->SetCollisionResponseToChannels(Saved.GetResponseContainer());
	TestTrue(TEXT("T-ENG-35 The player flies through the volume as it was saved"), FlyForward() > 300.0);

	return !HasAnyErrors();
}

// T-ENG-03: Enhanced Input CE-1..CE-7 (look, WASD, Space/C, Shift, Alt, wheel speed, Home + manual cancel, Title drift).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimGhostCameraControlsT03Test,
	"MurimGame.Runtime.T_ENG_03_GhostCameraControlsAndTitleDrift",
	GMurimCameraTestFlags)

bool FMurimGhostCameraControlsT03Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}

	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	AMurimPlayerController* PC = World->SpawnActor<AMurimPlayerController>();
	if (!GM || !PC)
	{
		return false;
	}

	GM->ReturnToTitle();
	AMurimGhostCamera* GhostCam = GM->GetGhostCamera();
	TestNotNull(TEXT("T-ENG-03 GhostCamera exists"), GhostCam);
	if (!GhostCam)
	{
		return false;
	}
	PC->SetGhostCamera(GhostCam);

	// Title drift advances deterministically without clock running
	const FMurimGhostCameraPose TitleBefore = GhostCam->GetPose();
	for (int32 Step = 0; Step < 10; ++Step)
	{
		GhostCam->StepCamera(0.05f, FMurimGhostCameraInput{});
	}
	const FMurimGhostCameraPose TitleAfter = GhostCam->GetPose();
	TestTrue(TEXT("T-ENG-03 Title waterfront drift moves smoothly"),
	         FVector::Dist2D(
	             FVector(TitleBefore.PositionCm.X, TitleBefore.PositionCm.Y, 0.0),
	             FVector(TitleAfter.PositionCm.X, TitleAfter.PositionCm.Y, 0.0)) > 5.0);

	// Enter LiveCity -> Shift (2.5x) / Alt (0.35x) / Wheel / Home / manual cancel
	GM->StartNewSession();
	PC->SetInputModeState(EMurimGameSessionState::LiveCity);

	const double StartX = GhostCam->GetPose().PositionCm.X;
	PC->InjectSyntheticKeyAxis(1, 0, 0, false, false);
	for (int32 Step = 0; Step < 10; ++Step)
	{
		PC->PlayerTick(0.05f);
	}
	const double BaseDeltaX = GhostCam->GetPose().PositionCm.X - StartX;
	TestTrue(TEXT("T-ENG-03 W forward moves along initial heading"), BaseDeltaX > 100.0);

	PC->ClearHeldInputs();
	GhostCam->SnapToHome(600.0);
	PC->InjectSyntheticWheelSteps(3.0f);
	PC->PlayerTick(0.05f);
	TestTrue(TEXT("T-ENG-03 Wheel up scales session speed (~1036.8 cm/s) without altering BaseFlightSpeed"),
	         FMath::IsNearlyEqual(GhostCam->GetPose().ActiveSessionSpeedCmPerSec, 600.0 * 1.2 * 1.2 * 1.2, 2.0));

	// Move away, trigger Home, then verify manual look cancels Home immediately with zero snap
	GhostCam->SetCameraPoseForPlaytest(2000.0, 2000.0, 1200.0, 45.0, -10.0);
	PC->TriggerReturnHome();
	PC->PlayerTick(0.05f);
	TestTrue(TEXT("T-ENG-03 Home transition started"), GhostCam->GetPose().bInHomeTransition);
	const FMurimVec3 PreCancelPos = GhostCam->GetPose().PositionCm;
	PC->InjectSyntheticMouseLook(FVector2D(15.0f, 0.0f));
	PC->PlayerTick(0.05f);
	TestFalse(TEXT("T-ENG-03 Manual input cancels Home transition immediately"), GhostCam->GetPose().bInHomeTransition);
	const FMurimVec3 PostCancelPos = GhostCam->GetPose().PositionCm;
	TestTrue(TEXT("T-ENG-03 Manual look cancel preserves resolved position with zero snap"),
	         FVector::Dist(FVector(PreCancelPos.X, PreCancelPos.Y, PreCancelPos.Z),
	                       FVector(PostCancelPos.X, PostCancelPos.Y, PostCancelPos.Z)) < 5.0);

	// Verify manual flight cancel parity from resolved pose with zero snap
	GhostCam->SetCameraPoseForPlaytest(2000.0, 2000.0, 1200.0, 45.0, -10.0);
	PC->TriggerReturnHome();
	PC->PlayerTick(0.05f);
	TestTrue(TEXT("T-ENG-03 Home transition started (flight cancel check)"), GhostCam->GetPose().bInHomeTransition);
	const FMurimVec3 PreFlightCancelPos = GhostCam->GetPose().PositionCm;
	PC->InjectSyntheticKeyAxis(1, 0, 0, false, false);
	PC->PlayerTick(0.05f);
	TestFalse(TEXT("T-ENG-03 Manual flight input cancels Home transition immediately"),
	          GhostCam->GetPose().bInHomeTransition);
	const FMurimVec3 PostFlightCancelPos = GhostCam->GetPose().PositionCm;
	TestTrue(TEXT("T-ENG-03 Manual flight cancel preserves resolved position with zero snap"),
	         FVector::Dist(FVector(PreFlightCancelPos.X, PreFlightCancelPos.Y, PreFlightCancelPos.Z),
	                       FVector(PostFlightCancelPos.X, PostFlightCancelPos.Y, PostFlightCancelPos.Z)) < 60.0);
	PC->ClearHeldInputs();

	// §2.3 Occluded Home routing via baked air links: closed-door room, upper floor, and below bridge.
	// Build a solid wall blocking direct line from (4000, 0, Z) to Home (-17200, -1800, 390).
	SpawnWallBlocker(World, FVector(3400.0, 0.0, 1000.0), FVector(40.0, 1200.0, 1200.0));
	// Bridge deck overhead at (4000, -2500, 560) blocking straight-up flight, plus west bridge
	// abutment/pier at (3400, -2500, 300) blocking direct -X line to Home so the camera must exit
	// laterally under the span and climb via LNK_Air_BridgeExit.
	SpawnWallBlocker(World, FVector(4000.0, -2500.0, 560.0), FVector(600.0, 600.0, 40.0));
	SpawnWallBlocker(World, FVector(3400.0, -2500.0, 300.0), FVector(40.0, 600.0, 300.0));

	TArray<FMurimAirLinkSpec> TestLinks;
	{
		FMurimAirLinkSpec RoomExit;
		RoomExit.Id = TEXT("LNK_Air_RoomExit");
		RoomExit.FromNode = TEXT("ROOM_Aperture");
		RoomExit.ToNode = TEXT("AIR_Overhead");
		RoomExit.PointsCm = {FVector(4000.0, 1400.0, 400.0), FVector(4000.0, 1400.0, 6500.0)};
		TestLinks.Add(RoomExit);

		FMurimAirLinkSpec BridgeExit;
		BridgeExit.Id = TEXT("LNK_Air_BridgeExit");
		BridgeExit.FromNode = TEXT("BRIDGE_Under");
		BridgeExit.ToNode = TEXT("AIR_Overhead");
		BridgeExit.PointsCm = {FVector(4800.0, -2500.0, 320.0), FVector(4800.0, -2500.0, 6500.0)};
		TestLinks.Add(BridgeExit);

		FMurimAirLinkSpec Overhead;
		Overhead.Id = TEXT("LNK_Air_OverheadHome");
		Overhead.FromNode = TEXT("AIR_Overhead");
		Overhead.ToNode = TEXT("AIR_Home");
		Overhead.PointsCm = {
			FVector(4000.0, 1400.0, 6500.0),
			FVector(-17200.0, -1800.0, 6500.0),
			FVector(-17200.0, -1800.0, 390.0),
		};
		TestLinks.Add(Overhead);
	}
	GhostCam->SetAirLinksForTest(TestLinks);

	const double PreservedSpeed = GhostCam->GetPose().ActiveSessionSpeedCmPerSec;
	const FVector OccludedStarts[3] = {
		FVector(4000.0, 0.0, 320.0),      // Closed-door room (wall blocks direct -X to Home)
		FVector(4000.0, 0.0, 900.0),      // Upper floor behind wall
		FVector(4000.0, -2500.0, 320.0),  // Below bridge deck (overhead deck blocks straight up)
	};
	for (int32 CaseIdx = 0; CaseIdx < 3; ++CaseIdx)
	{
		GhostCam->SetCameraPoseForPlaytest(OccludedStarts[CaseIdx].X, OccludedStarts[CaseIdx].Y,
		                                   OccludedStarts[CaseIdx].Z, 120.0, -15.0);
		GhostCam->RequestHomeTransition();
		TestTrue(FString::Printf(TEXT("T-ENG-03 Case %d planned multi-segment air-link route"), CaseIdx),
		         GhostCam->GetPlannedHomePathCm().Num() >= 3);
		for (int32 Step = 0; Step < 18; ++Step)
		{
			GhostCam->StepCamera(0.05f, FMurimGhostCameraInput{});
		}
		const FMurimGhostCameraPose& EndPose = GhostCam->GetPose();
		TestFalse(FString::Printf(TEXT("T-ENG-03 Case %d Home route finished within 0.90s"), CaseIdx),
		          EndPose.bInHomeTransition);
		TestTrue(FString::Printf(TEXT("T-ENG-03 Case %d reached Home position cleanly"), CaseIdx),
		         FVector::Dist(FVector(EndPose.PositionCm.X, EndPose.PositionCm.Y, EndPose.PositionCm.Z),
		                       FVector(-17200.0, -1800.0, 390.0)) < 15.0);
		TestTrue(FString::Printf(TEXT("T-ENG-03 Case %d preserved session flight speed"), CaseIdx),
		         FMath::IsNearlyEqual(EndPose.ActiveSessionSpeedCmPerSec, PreservedSpeed, 0.5));
	}

	return !HasAnyErrors();
}

// T-ENG-04: Esc, Pass Time [T], and non-stacking OS focus loss cleanup & auto-pause.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimFocusLossAndPauseT04Test,
	"MurimGame.Runtime.T_ENG_04_EscPassTimeAndFocusLoss",
	GMurimCameraTestFlags)

bool FMurimFocusLossAndPauseT04Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	if (!World)
	{
		return false;
	}

	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	AMurimPlayerController* PC = World->SpawnActor<AMurimPlayerController>();
	if (!GM || !TW || !PC)
	{
		return false;
	}

	GM->StartNewSession();
	AMurimGhostCamera* GhostCam = GM->GetGhostCamera();
	if (!GhostCam)
	{
		return false;
	}
	PC->SetGhostCamera(GhostCam);
	PC->SetInputModeState(EMurimGameSessionState::LiveCity);

	// Hold W+Space+Shift -> build velocity -> Esc pauses cleanly and zeroes motion
	PC->InjectSyntheticKeyAxis(1, 0, 1, true, false);
	for (int32 Step = 0; Step < 5; ++Step)
	{
		PC->PlayerTick(0.05f);
	}
	GM->OpenPauseMenu();
	TestTrue(TEXT("T-ENG-04 PauseMenu pauses simulation"), TW->IsPaused());
	TestTrue(TEXT("T-ENG-04 Velocity zeroed immediately on pause"),
	         FMath::IsNearlyZero(GhostCam->GetCameraModel().GetVelocityCmPerSec().X, 1e-4) &&
	         FMath::IsNearlyZero(GhostCam->GetCameraModel().GetVelocityCmPerSec().Z, 1e-4));

	// OS focus loss while PauseMenu is already open must NOT stack or corrupt bPausedBeforeMenu
	PC->SimulateApplicationFocusChanged(false);
	TestEqual(TEXT("T-ENG-04 SessionState stays PauseMenu (non-stacking)"),
	          static_cast<uint8>(GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PauseMenu));
	PC->SimulateApplicationFocusChanged(true);
	GM->ClosePauseMenu();
	TestFalse(TEXT("T-ENG-04 Resuming after non-stacked focus loss unpauses cleanly"), TW->IsPaused());

	// [T] opens PassTimeModal & pauses; OS focus loss in live play pauses cleanly
	GM->HandlePassTimeTogglePressed();
	TestEqual(TEXT("T-ENG-04 [T] opens PassTimeModal"),
	          static_cast<uint8>(GM->GetSessionState()),
	          static_cast<uint8>(EMurimGameSessionState::PassTimeModal));
	TestTrue(TEXT("T-ENG-04 PassTimeModal pauses simulation"), TW->IsPaused());
	GM->ClosePassTimeModal();
	TestFalse(TEXT("T-ENG-04 Cancelling PassTimeModal unpauses"), TW->IsPaused());

	PC->SimulateApplicationFocusChanged(false);
	TestTrue(TEXT("T-ENG-04 Live OS focus loss auto-pauses clock"), TW->IsPaused());
	TestFalse(TEXT("T-ENG-04 Window focus cleared on focus loss"), PC->IsWindowFocused());

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
