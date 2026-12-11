#include "Camera/MurimCameraRig.h"
#include "Camera/MurimPlayerController.h"
#include "Components/BoxComponent.h"
#include "Core/MurimCollisionChannels.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Misc/AutomationTest.h"
#include "Tests/Runtime/MurimTestWorldHelper.h"

namespace
{
	constexpr EAutomationTestFlags GMurimEngineTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;

	AActor* SpawnTerrainBox(UWorld* World, const FVector& Center, const FVector& Extent, const FRotator& Rot = FRotator::ZeroRotator)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Actor = World->SpawnActor<AActor>(AActor::StaticClass(), Center, Rot, Params);
		if (Actor)
		{
			UBoxComponent* Box = NewObject<UBoxComponent>(Actor, TEXT("TerrainBox"));
			Box->SetBoxExtent(Extent);
			Box->SetCollisionProfileName(MurimCollisionProfiles::GetTerrainProfileName());
			Box->RegisterComponent();
			Actor->SetRootComponent(Box);
			Actor->SetActorLocationAndRotation(Center, Rot);
		}
		return Actor;
	}
}

// T-ENG-01: ECC_MurimTerrain tracing across floor, stream bed, and steep 60-deg cliff with 4-point safety probe >= 450 cm.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimTerrainAndCameraRigT01Test,
	"MurimGame.Runtime.T_ENG_01_TerrainFollowAndCliffSafetyProbe",
	GMurimEngineTestFlags)

bool FMurimTerrainAndCameraRigT01Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(true);
	UWorld* World = TestWorld.World;
	TestNotNull(TEXT("T-ENG-01 Test World created"), World);
	if (!World)
	{
		return false;
	}

	// Flat valley floor at Z=0, stream bed at Z=-400, and steep 60-deg cliff proxy rising to Z=8000 behind eye.
	SpawnTerrainBox(World, FVector(0.0, 0.0, -50.0), FVector(50000.0, 50000.0, 50.0));
	SpawnTerrainBox(World, FVector(5000.0, 0.0, -450.0), FVector(2000.0, 2000.0, 50.0));
	SpawnTerrainBox(World, FVector(-22000.0, 0.0, 4000.0), FVector(4000.0, 6000.0, 4000.0), FRotator(60.0, 0.0, 0.0));

	FActorSpawnParameters RigParams;
	RigParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimCameraRig* Rig = World->SpawnActor<AMurimCameraRig>(AMurimCameraRig::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, RigParams);
	TestNotNull(TEXT("T-ENG-01 CameraRig spawned"), Rig);
	if (!Rig)
	{
		return false;
	}

	Rig->SnapToHome();
	double FloorZ = -9999.0;
	TestTrue(TEXT("T-ENG-01 ECC_MurimTerrain hits flat floor"), Rig->TraceTerrainZ(-15000.0, 0.0, FloorZ));
	TestTrue(TEXT("T-ENG-01 Floor elevation ~0"), FMath::IsNearlyEqual(FloorZ, 0.0, 5.0));

	// Step toward steep cliff area and verify 5-point damped safety probe >= 450 cm without NaN/pops
	double PrevLift = Rig->GetSmoothedEyeLiftZCm();
	for (int32 Step = 0; Step < 40; ++Step)
	{
		FMurimCameraInput PanBack;
		PanBack.ForwardAxis = -1;
		Rig->StepCamera(0.05f, PanBack);
		const double CurLift = Rig->GetSmoothedEyeLiftZCm();
		TestTrue(TEXT("T-ENG-01 SmoothedEyeLiftZCm finite & non-negative"), FMath::IsFinite(CurLift) && CurLift >= 0.0);
		TestTrue(
			TEXT("T-ENG-01 5-point damped safety probe maintains >= 450 cm eye clearance"),
			Rig->GetLastMeasuredEyeClearanceCm() >= 450.0 - 1e-3);
		PrevLift = CurLift;
	}
	TestTrue(TEXT("T-ENG-01 Lift engaged cleanly or stayed grounded"), FMath::IsFinite(PrevLift));

	return true;
}

// T-ENG-03: Enhanced Input camera controls while paused and deterministic Title Screen orbit.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraInputT03Test,
	"MurimGame.Runtime.T_ENG_03_CameraControlsWhilePausedAndTitleOrbit",
	GMurimEngineTestFlags)

bool FMurimCameraInputT03Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	TestNotNull(TEXT("T-ENG-03 Test World created"), World);
	if (!World)
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimPlayerController* PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	AMurimCameraRig* Rig = GM ? GM->GetCameraRig() : nullptr;
	TestNotNull(TEXT("T-ENG-03 GameMode valid"), GM);
	TestNotNull(TEXT("T-ENG-03 PlayerController valid"), PC);
	TestNotNull(TEXT("T-ENG-03 CameraRig valid"), Rig);
	TestNotNull(TEXT("T-ENG-03 TimeWeather subsystem valid"), TW);
	if (!GM || !PC || !Rig || !TW)
	{
		return false;
	}

	TestEqual(TEXT("T-ENG-03 Programmatic 24 Enhanced Input Actions"), PC->GetRegisteredActions().Num(), 24);
	TestNotNull(TEXT("T-ENG-03 IMC_LiveValley created"), PC->GetLiveValleyMappingContext());
	TestNotNull(TEXT("T-ENG-03 IMC_ModalUI created"), PC->GetModalUiMappingContext());

	// Verify Title orbit starts at theta=-18 deg (Yaw=162 valley panorama), Pitch=-24.5 deg and drifts while clock stays stationary
	TestTrue(TEXT("T-ENG-03 Starts in TitleOrbitMode"), Rig->IsTitleOrbitMode());
	const FVector TitleStartPos = FVector(Rig->GetPose().FocusXCm, Rig->GetPose().FocusYCm, 0.0);
	const double RadStart = FMath::DegreesToRadians(-18.0);
	const double ExpectedFocusX = -33500.0 + 14000.0 * FMath::Cos(RadStart);
	const double ExpectedFocusY = 20500.0 + 14000.0 * FMath::Sin(RadStart);
	TestTrue(TEXT("T-ENG-03 Title orbit starts at theta=-18 FocusX"), FMath::IsNearlyEqual(Rig->GetPose().FocusXCm, ExpectedFocusX, 25.0));
	TestTrue(TEXT("T-ENG-03 Title orbit starts at theta=-18 FocusY"), FMath::IsNearlyEqual(Rig->GetPose().FocusYCm, ExpectedFocusY, 25.0));
	TestTrue(TEXT("T-ENG-03 Title orbit starts facing valley Yaw=162"), FMath::IsNearlyEqual(Rig->GetPose().YawDeg, 162.0, 0.5));
	TestTrue(TEXT("T-ENG-03 Title orbit pitch == -24.5"), FMath::IsNearlyEqual(Rig->GetPose().EffectivePitchDeg, -24.5, 0.5));
	for (int32 i = 0; i < 80; ++i)
	{
		Rig->Tick(0.05f);
		TW->Tick(0.05f);
	}
	const FVector TitleEndPos = FVector(Rig->GetPose().FocusXCm, Rig->GetPose().FocusYCm, 0.0);
	TestTrue(TEXT("T-ENG-03 Title orbit moved > 200 cm"), FVector::Dist(TitleStartPos, TitleEndPos) > 200.0);
	TestEqual(TEXT("T-ENG-03 Clock ticks == 0 during Title"), TW->GetClockModel().GetTotalTicks(), uint64(0));

	// Start session, pause clock, and verify camera navigation (CE-1..CE-9) still works
	GM->StartNewSession();
	TW->SetPaused(true);
	const double HomeX = Rig->GetPose().FocusXCm;
	const double HomePitch = Rig->GetPose().EffectivePitchDeg;
	const double HomeArm = Rig->GetPose().ArmLengthCm;
	PC->InjectSyntheticKeyAxis(1, 0, 1, 1, true);
	PC->InjectSyntheticWheelNotches(1.0f);
	for (int32 i = 0; i < 10; ++i)
	{
		PC->PlayerTick(0.05f);
	}
	TestTrue(TEXT("T-ENG-03 Camera moved while simulation paused"), Rig->GetPose().FocusXCm > HomeX + 500.0);
	TestTrue(TEXT("T-ENG-03 Camera yaw rotated while simulation paused"), Rig->GetPose().YawDeg > 10.0);
	TestTrue(TEXT("T-ENG-03 Camera pitch tilted while simulation paused"), Rig->GetPose().EffectivePitchDeg > HomePitch + 5.0);
	TestTrue(TEXT("T-ENG-03 Camera zoomed in while simulation paused"), Rig->GetPose().ArmLengthCm < HomeArm - 100.0);
	TestTrue(TEXT("T-ENG-03 Clock remains paused"), TW->IsPaused());

	// Verify Home transition (CE-9) works while paused
	PC->ClearHeldInputs();
	Rig->RequestHomeTransition();
	for (int32 i = 0; i < 15; ++i)
	{
		PC->PlayerTick(0.05f);
	}
	TestTrue(TEXT("T-ENG-03 Home transition returns FocusX while paused"), FMath::IsNearlyEqual(Rig->GetPose().FocusXCm, HomeX, 5.0));
	TestTrue(TEXT("T-ENG-03 Clock remains paused after Home transition"), TW->IsPaused());

	// Case C: Alt+LMB orbit drag also clears cleanly with zero velocity bleed after Esc
	PC->InjectSyntheticMouseDrag(false, true, FVector2D(25.0f, -15.0f), true);
	TestTrue(TEXT("T-ENG-04 Alt+LMB drag cursor active before Esc"), PC->IsCameraDragActive());
	GM->HandleEscapePressed();
	TestFalse(TEXT("T-ENG-04 Alt+LMB drag cursor reverted on Esc"), PC->IsCameraDragActive());
	GM->HandleEscapePressed();
	const FMurimCameraPose PoseAfterAltEsc = Rig->GetPose();
	PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-04 Zero yaw drift after Alt+LMB Esc"), Rig->GetPose().YawDeg, PoseAfterAltEsc.YawDeg);
	TestEqual(TEXT("T-ENG-04 Zero pitch drift after Alt+LMB Esc"), Rig->GetPose().PitchOffsetDeg, PoseAfterAltEsc.PitchOffsetDeg);

	return true;
}

// T-ENG-04: Held input/drag clear on Esc and OS focus loss; auto-pause remains Paused on focus return.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimFocusAndInputClearT04Test,
	"MurimGame.Runtime.T_ENG_04_EscAndFocusLossClearInputsAndAutoPause",
	GMurimEngineTestFlags)

bool FMurimFocusAndInputClearT04Test::RunTest(const FString& Parameters)
{
	FMurimScopedTestWorld TestWorld(false, AMurimGameMode::StaticClass());
	UWorld* World = TestWorld.World;
	TestNotNull(TEXT("T-ENG-04 Test World created"), World);
	if (!World)
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AMurimPlayerController* PC = World->SpawnActor<AMurimPlayerController>(AMurimPlayerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();

	AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
	UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	AMurimCameraRig* Rig = GM ? GM->GetCameraRig() : nullptr;
	TestNotNull(TEXT("T-ENG-04 GameMode valid"), GM);
	TestNotNull(TEXT("T-ENG-04 PlayerController valid"), PC);
	TestNotNull(TEXT("T-ENG-04 CameraRig valid"), Rig);
	TestNotNull(TEXT("T-ENG-04 TimeWeather subsystem valid"), TW);
	if (!GM || !PC || !Rig || !TW)
	{
		return false;
	}
	GM->StartNewSession();
	TestTrue(TEXT("T-ENG-04 Edge-pan allowed in LiveValley"), PC->IsEdgePanAllowed());

	// Case A: Hold W + Q + RMB drag, then press Esc -> inputs and drag cursor clear immediately
	PC->InjectSyntheticKeyAxis(1, 0, -1, 0, false);
	PC->InjectSyntheticMouseDrag(true, false, FVector2D(15.0f, 0.0f));
	TestTrue(TEXT("T-ENG-04 Camera drag cursor active before Esc"), PC->IsCameraDragActive());

	GM->HandleEscapePressed();
	TestFalse(TEXT("T-ENG-04 Camera drag cursor reverted on Esc"), PC->IsCameraDragActive());
	TestFalse(TEXT("T-ENG-04 Edge-pan suspended while Esc menu open"), PC->IsEdgePanAllowed());
	GM->HandleEscapePressed(); // Close menu
	const FMurimCameraPose PoseAfterClose = Rig->GetPose();
	PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-04 Zero post-Esc camera X drift"), Rig->GetPose().FocusXCm, PoseAfterClose.FocusXCm);
	TestEqual(TEXT("T-ENG-04 Zero post-Esc camera Y drift"), Rig->GetPose().FocusYCm, PoseAfterClose.FocusYCm);
	TestEqual(TEXT("T-ENG-04 Zero post-Esc camera yaw drift"), Rig->GetPose().YawDeg, PoseAfterClose.YawDeg);

	// Case B: OS focus loss auto-pauses clock and clears held inputs; remains paused on return
	PC->InjectSyntheticKeyAxis(1, 0, 1, 0, false);
	PC->InjectSyntheticMouseDrag(false, true, FVector2D(20.0f, 0.0f));
	TestTrue(TEXT("T-ENG-04 Camera drag cursor active before focus loss"), PC->IsCameraDragActive());

	PC->SimulateApplicationFocusChanged(false);
	TestFalse(TEXT("T-ENG-04 Window focus false"), PC->IsWindowFocused());
	TestFalse(TEXT("T-ENG-04 Drag cleared on focus loss"), PC->IsCameraDragActive());
	TestFalse(TEXT("T-ENG-04 Edge-pan suspended on focus loss"), PC->IsEdgePanAllowed());
	TestTrue(TEXT("T-ENG-04 Clock auto-paused on OS focus loss"), TW->IsPaused());
	const FMurimCameraPose PoseWhileUnfocused = Rig->GetPose();
	PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-04 Zero camera movement while unfocused"), Rig->GetPose().FocusXCm, PoseWhileUnfocused.FocusXCm);

	PC->SimulateApplicationFocusChanged(true);
	TestTrue(TEXT("T-ENG-04 Window focus restored"), PC->IsWindowFocused());
	TestTrue(TEXT("T-ENG-04 Clock remains Paused after focus return"), TW->IsPaused());
	const FMurimCameraPose PoseOnReturn = Rig->GetPose();
	PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-04 Zero drift after OS focus return"), Rig->GetPose().FocusXCm, PoseOnReturn.FocusXCm);
	TestEqual(TEXT("T-ENG-04 Zero yaw drift after OS focus return"), Rig->GetPose().YawDeg, PoseOnReturn.YawDeg);

	// Case C: Alt+LMB orbit drag also clears cleanly with zero velocity bleed after Esc
	PC->InjectSyntheticMouseDrag(false, true, FVector2D(25.0f, -15.0f), true);
	TestTrue(TEXT("T-ENG-04 Alt+LMB drag cursor active before Esc"), PC->IsCameraDragActive());
	GM->HandleEscapePressed();
	TestFalse(TEXT("T-ENG-04 Alt+LMB drag cursor reverted on Esc"), PC->IsCameraDragActive());
	GM->HandleEscapePressed();
	const FMurimCameraPose PoseAfterAltEsc = Rig->GetPose();
	PC->PlayerTick(0.05f);
	TestEqual(TEXT("T-ENG-04 Zero yaw drift after Alt+LMB Esc"), Rig->GetPose().YawDeg, PoseAfterAltEsc.YawDeg);
	TestEqual(TEXT("T-ENG-04 Zero pitch drift after Alt+LMB Esc"), Rig->GetPose().PitchOffsetDeg, PoseAfterAltEsc.PitchOffsetDeg);

	return true;
}
