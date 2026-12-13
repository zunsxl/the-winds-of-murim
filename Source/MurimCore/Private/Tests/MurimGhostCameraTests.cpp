#include "Misc/AutomationTest.h"
#include "MurimGhostCameraModel.h"

namespace
{
constexpr EAutomationTestFlags GMurimGhostCamTestFlags =
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::ClientContext |
    EAutomationTestFlags::CommandletContext | EAutomationTestFlags::ProductFilter;
}

// T-CORE-07: Bounded pitch [-85, +85] without gimbal flip, yaw wrap [0, 360), Mouse Wheel 1.20x stepping clamped to [150, 3600].
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGhostCameraT07Test,
                                 "MurimCore.GhostCamera.T_CORE_07_PitchYawBoundsAndWheelSpeedStepping",
                                 GMurimGhostCamTestFlags)

bool FMurimGhostCameraT07Test::RunTest(const FString& Parameters)
{
	FMurimGhostCameraModel Cam;
	TestEqual(TEXT("T-CORE-07 Default speed == 600 cm/s"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 600.0);

	// Pitch clamp [-85, +85] without wind-up
	FMurimGhostCameraInput LookUp;
	LookUp.MouseDeltaYCounts = -2000.0; // non-inverted: -Y looks up (+pitch)
	Cam.Step(0.05, LookUp);
	TestEqual(TEXT("T-CORE-07 Max pitch clamped to +85"), Cam.GetPose().PitchDeg, 85.0);

	FMurimGhostCameraInput LookSlightlyDown;
	LookSlightlyDown.MouseDeltaYCounts = 10.0 / 0.14; // +10 deg downward immediately from +85 (no wind-up)
	Cam.Step(0.05, LookSlightlyDown);
	TestTrue(TEXT("T-CORE-07 No pitch wind-up"), FMath::IsNearlyEqual(Cam.GetPose().PitchDeg, 75.0, 1e-4));

	FMurimGhostCameraInput LookDown;
	LookDown.MouseDeltaYCounts = 4000.0;
	Cam.Step(0.05, LookDown);
	TestEqual(TEXT("T-CORE-07 Min pitch clamped to -85"), Cam.GetPose().PitchDeg, -85.0);

	// Yaw wrap [0, 360)
	FMurimGhostCameraInput YawWrap;
	YawWrap.MouseDeltaXCounts = 3600.0 / 0.14;
	Cam.Step(0.05, YawWrap);
	TestTrue(TEXT("T-CORE-07 Yaw stays in [0, 360)"), Cam.GetPose().YawDeg >= 0.0 && Cam.GetPose().YawDeg < 360.0);

	// Wheel stepping 1.20x clamped to [150, 3600] without mutating saved BaseFlightSpeed
	Cam.SnapToHome(600.0);
	FMurimGhostCameraInput WheelUp;
	WheelUp.WheelSteps = 1.0;
	WheelUp.SavedBaseFlightSpeedCmPerSec = 600.0;
	Cam.Step(0.05, WheelUp);
	TestTrue(TEXT("T-CORE-07 1 wheel step up == 720 cm/s"),
	         FMath::IsNearlyEqual(Cam.GetPose().ActiveSessionSpeedCmPerSec, 720.0, 1e-4));

	WheelUp.WheelSteps = 20.0;
	Cam.Step(0.05, WheelUp);
	TestEqual(TEXT("T-CORE-07 Max session speed clamped to 3600"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 3600.0);

	FMurimGhostCameraInput WheelDown;
	WheelDown.WheelSteps = -40.0;
	Cam.Step(0.05, WheelDown);
	TestEqual(TEXT("T-CORE-07 Min session speed clamped to 150"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 150.0);

	// SnapToHome restores saved base flight speed
	Cam.SnapToHome(750.0);
	TestEqual(TEXT("T-CORE-07 SnapToHome restores saved BaseFlightSpeed"),
	          Cam.GetPose().ActiveSessionSpeedCmPerSec, 750.0);

	return true;
}

// T-CORE-08: Opposing axis cancellation (W+S, A+D, Space+C), Shift (2.5x), Alt (0.35x), Shift+Alt (1.0x), Sensitivity & InvertLookY.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGhostCameraT08Test,
                                 "MurimCore.GhostCamera.T_CORE_08_OpposingAxesModifiersAndLookPrefs",
                                 GMurimGhostCamTestFlags)

bool FMurimGhostCameraT08Test::RunTest(const FString& Parameters)
{
	// Opposing axes cancel to exact 0.0
	FMurimGhostCameraModel Cam;
	const FMurimVec3 StartPos = Cam.GetPose().PositionCm;
	FMurimGhostCameraInput Opp;
	Opp.ForwardAxis = 1 - 1; // W+S
	Opp.RightAxis = 1 - 1;   // D+A
	Opp.UpAxis = 1 - 1;      // Space+C
	const FMurimVec3 DesiredOpp = Cam.Step(0.05, Opp);
	TestEqual(TEXT("T-CORE-08 Opposing axes zero X"), DesiredOpp.X, StartPos.X);
	TestEqual(TEXT("T-CORE-08 Opposing axes zero Y"), DesiredOpp.Y, StartPos.Y);
	TestEqual(TEXT("T-CORE-08 Opposing axes zero Z"), DesiredOpp.Z, StartPos.Z);

	// Shift 2.5x, Alt 0.35x, Shift+Alt 1.0x displacement ratios
	auto MeasureSpeed = [](bool bShift, bool bAlt) -> double
	{
		FMurimGhostCameraModel M;
		M.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
		FMurimGhostCameraInput In;
		In.ForwardAxis = 1;
		In.bShiftHeld = bShift;
		In.bAltHeld = bAlt;
		for (int32 i = 0; i < 40; ++i)
		{
			M.CommitResolvedPosition(M.Step(0.05, In));
		}
		return M.GetVelocityCmPerSec().X;
	};
	const double BaseV = MeasureSpeed(false, false);
	const double ShiftV = MeasureSpeed(true, false);
	const double AltV = MeasureSpeed(false, true);
	const double BothV = MeasureSpeed(true, true);
	TestTrue(TEXT("T-CORE-08 Base speed ~600 cm/s"), FMath::IsNearlyEqual(BaseV, 600.0, 1.0));
	TestTrue(TEXT("T-CORE-08 Shift speed == 2.5x base"), FMath::IsNearlyEqual(ShiftV / BaseV, 2.50, 1e-3));
	TestTrue(TEXT("T-CORE-08 Alt speed == 0.35x base"), FMath::IsNearlyEqual(AltV / BaseV, 0.35, 1e-3));
	TestTrue(TEXT("T-CORE-08 Shift+Alt resolves to 1.0x base"), FMath::IsNearlyEqual(BothV / BaseV, 1.00, 1e-3));

	// Sensitivity scaling & bInvertLookY sign flip
	FMurimGhostCameraModel LookA;
	FMurimGhostCameraModel LookB;
	LookA.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	LookB.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);

	FMurimGhostCameraInput InA;
	InA.MouseDeltaXCounts = 100.0;
	InA.MouseDeltaYCounts = 50.0;
	InA.MouseSensitivity = 2.0;
	InA.bInvertLookY = false;
	LookA.Step(0.05, InA);

	FMurimGhostCameraInput InB = InA;
	InB.MouseSensitivity = 1.0;
	InB.bInvertLookY = true;
	LookB.Step(0.05, InB);

	TestTrue(TEXT("T-CORE-08 Yaw scales with sensitivity (2x)"),
	         FMath::IsNearlyEqual(LookA.GetPose().YawDeg, LookB.GetPose().YawDeg * 2.0, 1e-4));
	TestTrue(TEXT("T-CORE-08 Pitch sign flips on bInvertLookY"),
	         LookA.GetPose().PitchDeg < 0.0 && LookB.GetPose().PitchDeg > 0.0 &&
	             FMath::IsNearlyEqual(LookA.GetPose().PitchDeg, -2.0 * LookB.GetPose().PitchDeg, 1e-4));

	return true;
}

// T-CORE-09: Silent perimeter [-255,+235]x[-280,+280] m, water floor (>= 95 cm), sky ceiling (<= 16000 cm), Home transition & manual cancel.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGhostCameraT09Test,
                                 "MurimCore.GhostCamera.T_CORE_09_BoundsClampingAndHomeTransition",
                                 GMurimGhostCamTestFlags)

bool FMurimGhostCameraT09Test::RunTest(const FString& Parameters)
{
	FMurimGhostCameraModel Cam;
	// Drive past West perimeter, South perimeter, Water floor, and Sky ceiling
	Cam.SetPoseForTest(FMurimVec3{-25400.0, -27900.0, 100.0}, 180.0, 0.0);
	FMurimGhostCameraInput PushOut;
	PushOut.ForwardAxis = 1; // West (-X)
	PushOut.RightAxis = 1;   // South (-Y at yaw 180 -> wait: RightXY=(-sin(180), cos(180))=(0,-1))
	PushOut.UpAxis = -1;     // Down
	PushOut.bShiftHeld = true;
	for (int32 i = 0; i < 60; ++i)
	{
		Cam.CommitResolvedPosition(Cam.Step(0.05, PushOut));
	}
	TestTrue(TEXT("T-CORE-09 West clamp >= -25500 cm"), Cam.GetPose().PositionCm.X >= -25500.0);
	TestTrue(TEXT("T-CORE-09 South clamp >= -28000 cm"), Cam.GetPose().PositionCm.Y >= -28000.0);
	TestTrue(TEXT("T-CORE-09 Water floor clamp >= 95 cm"), Cam.GetPose().PositionCm.Z >= 95.0);

	// Sky ceiling clamp
	Cam.SetPoseForTest(FMurimVec3{23400.0, 27900.0, 15900.0}, 0.0, 0.0);
	FMurimGhostCameraInput PushSky;
	PushSky.ForwardAxis = 1; // East (+X)
	PushSky.RightAxis = 1;   // North (+Y)
	PushSky.UpAxis = 1;      // Up
	PushSky.bShiftHeld = true;
	for (int32 i = 0; i < 60; ++i)
	{
		Cam.CommitResolvedPosition(Cam.Step(0.05, PushSky));
	}
	TestTrue(TEXT("T-CORE-09 East clamp <= +23500 cm"), Cam.GetPose().PositionCm.X <= 23500.0);
	TestTrue(TEXT("T-CORE-09 North clamp <= +28000 cm"), Cam.GetPose().PositionCm.Y <= 28000.0);
	TestTrue(TEXT("T-CORE-09 Sky ceiling clamp <= 16000 cm"), Cam.GetPose().PositionCm.Z <= 16000.0);

	// Uninterrupted Home transition reaches Twin-Ford Wharf
	Cam.RequestHomeTransition();
	TestTrue(TEXT("T-CORE-09 Home transition active"), Cam.GetPose().bInHomeTransition);
	FMurimGhostCameraInput EmptyInput;
	for (int32 i = 0; i < 25; ++i)
	{
		Cam.CommitResolvedPosition(Cam.Step(0.05, EmptyInput));
	}
	TestFalse(TEXT("T-CORE-09 Home transition completed"), Cam.GetPose().bInHomeTransition);
	TestTrue(TEXT("T-CORE-09 Reached Twin-Ford Wharf HomePos X"),
	         FMath::IsNearlyEqual(Cam.GetPose().PositionCm.X, -17200.0, 1.0));
	TestTrue(TEXT("T-CORE-09 Reached Twin-Ford Wharf HomePos Z"),
	         FMath::IsNearlyEqual(Cam.GetPose().PositionCm.Z, 390.0, 1.0));

	// Interrupted Home transition cancels on same frame of manual input
	Cam.SetPoseForTest(FMurimVec3{5000.0, 5000.0, 2000.0}, 90.0, 0.0);
	Cam.RequestHomeTransition();
	Cam.CommitResolvedPosition(Cam.Step(0.05, EmptyInput));
	TestTrue(TEXT("T-CORE-09 Home transition still active mid-glide"), Cam.GetPose().bInHomeTransition);
	FMurimGhostCameraInput ManualCancel;
	ManualCancel.ForwardAxis = 1;
	Cam.CommitResolvedPosition(Cam.Step(0.05, ManualCancel));
	TestFalse(TEXT("T-CORE-09 Manual input cancels Home transition same frame"), Cam.GetPose().bInHomeTransition);

	return true;
}

// T-CORE-13: C1 rational damping, Title drift determinism, and instant zero-drift ResetMotion().
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGhostCameraT13Test,
                                 "MurimCore.GhostCamera.T_CORE_13_RationalDampingTitleDriftAndResetMotion",
                                 GMurimGhostCamTestFlags)

bool FMurimGhostCameraT13Test::RunTest(const FString& Parameters)
{
	FMurimGhostCameraModel Cam;
	Cam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);

	// Smooth C1 acceleration (sub-100% on tick 1, increasing monotonically)
	FMurimGhostCameraInput MoveFwd;
	MoveFwd.ForwardAxis = 1;
	Cam.CommitResolvedPosition(Cam.Step(0.05, MoveFwd));
	const double Vel1 = Cam.GetVelocityCmPerSec().X;
	Cam.CommitResolvedPosition(Cam.Step(0.05, MoveFwd));
	const double Vel2 = Cam.GetVelocityCmPerSec().X;
	TestTrue(TEXT("T-CORE-13 C1 rational acceleration monotonic"), Vel1 > 0.0 && Vel2 > Vel1 && Vel2 < 600.0);

	// Instant zero-drift ResetMotion()
	Cam.ResetMotion();
	TestEqual(TEXT("T-CORE-13 ResetMotion zeroes VelX"), Cam.GetVelocityCmPerSec().X, 0.0);
	TestEqual(TEXT("T-CORE-13 ResetMotion zeroes VelY"), Cam.GetVelocityCmPerSec().Y, 0.0);
	TestEqual(TEXT("T-CORE-13 ResetMotion zeroes VelZ"), Cam.GetVelocityCmPerSec().Z, 0.0);
	const FMurimVec3 PosAfterReset = Cam.GetPose().PositionCm;
	const FMurimVec3 StepAfterReset = Cam.Step(0.05, FMurimGhostCameraInput{});
	TestEqual(TEXT("T-CORE-13 Zero post-reset X drift"), StepAfterReset.X, PosAfterReset.X);
	TestEqual(TEXT("T-CORE-13 Zero post-reset Y drift"), StepAfterReset.Y, PosAfterReset.Y);
	TestEqual(TEXT("T-CORE-13 Zero post-reset Z drift"), StepAfterReset.Z, PosAfterReset.Z);

	// Deterministic Title drift
	FMurimVec3 PosA, PosB;
	double YawA = 0.0, PitchA = 0.0, YawB = 0.0, PitchB = 0.0;
	Cam.EvaluateTitleDrift(12.0, PosA, YawA, PitchA);
	Cam.EvaluateTitleDrift(12.0, PosB, YawB, PitchB);
	TestEqual(TEXT("T-CORE-13 Title drift X bit-exact"), PosA.X, PosB.X);
	TestEqual(TEXT("T-CORE-13 Title drift Yaw bit-exact"), YawA, YawB);
	FMurimVec3 PosT0, PosT24;
	double Yaw0 = 0.0, Pitch0 = 0.0, Yaw24 = 0.0, Pitch24 = 0.0;
	Cam.EvaluateTitleDrift(0.0, PosT0, Yaw0, Pitch0);
	Cam.EvaluateTitleDrift(24.0, PosT24, Yaw24, Pitch24);
	TestTrue(TEXT("T-CORE-13 Title drift traverses Twin-Ford waterfront over 24s"),
	         FMath::Abs(PosT24.Y - PosT0.Y) > 15000.0);

	return true;
}
