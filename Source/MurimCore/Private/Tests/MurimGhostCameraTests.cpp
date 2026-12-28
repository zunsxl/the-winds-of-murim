#if WITH_DEV_AUTOMATION_TESTS && (!defined(UE_BUILD_SHIPPING) || !UE_BUILD_SHIPPING)

#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimGhostCameraModel.h"
#include <limits>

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

	return !HasAnyErrors();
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

	return !HasAnyErrors();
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
	PushOut.RightAxis = 1;   // South (-Y at yaw 180: RightXY=(-sin(180), cos(180))=(0,-1))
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

	return !HasAnyErrors();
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
	TestEqual(TEXT("T-CORE-13 Title drift Pitch bit-exact"), PitchA, PitchB);
	FMurimVec3 PosT0, PosT24;
	double Yaw0 = 0.0, Pitch0 = 0.0, Yaw24 = 0.0, Pitch24 = 0.0;
	Cam.EvaluateTitleDrift(0.0, PosT0, Yaw0, Pitch0);
	Cam.EvaluateTitleDrift(24.0, PosT24, Yaw24, Pitch24);
	TestTrue(TEXT("T-CORE-13 Title drift traverses Twin-Ford waterfront over 24s"),
	         FMath::Abs(PosT24.Y - PosT0.Y) > 15000.0);

	return !HasAnyErrors();
}

// T-CORE-07/08/09/13: All 15 public methods, soft-clamp taper ratio, fractional/NaN wheel, pause, decel snap, CommitResolvedPose, full Title drift.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMurimGhostCameraContractsTest,
                                 "MurimCore.GhostCamera.T_CORE_09_SoftClampEdgesAndPoseCommit",
                                 GMurimGhostCamTestFlags)

bool FMurimGhostCameraContractsTest::RunTest(const FString& Parameters)
{
	const double Nan = std::numeric_limits<double>::quiet_NaN();

	// 1. Ctor, Configure, GetCameraConfig, GetBoundsConfig (custom valid + invalid fallback)
	FMurimGhostCameraConfig CustomCam;
	CustomCam.DefaultBaseFlightSpeedCmPerSec = 900.0;
	CustomCam.HomePosCm = FMurimVec3{100.0, 200.0, 500.0};
	CustomCam.HomeYawDeg = 45.0;
	CustomCam.HomePitchDeg = -10.0;
	FMurimShuangjinBoundsConfig CustomBounds;
	CustomBounds.SoftClampMarginCm = 60.0; // < 120 cm to exercise VertSoftMargin < 120 branch

	FMurimGhostCameraModel CustomModel(CustomCam, CustomBounds);
	TestEqual(TEXT("T-CORE-09 Custom CamConfig preserved"),
	          CustomModel.GetCameraConfig().DefaultBaseFlightSpeedCmPerSec, 900.0);
	TestEqual(TEXT("T-CORE-09 Custom BoundsConfig preserved"), CustomModel.GetBoundsConfig().SoftClampMarginCm, 60.0);
	TestEqual(TEXT("T-CORE-09 Ctor snapped to custom HomePos X"), CustomModel.GetPose().PositionCm.X, 100.0);
	TestEqual(TEXT("T-CORE-09 Ctor snapped to custom HomeYaw"), CustomModel.GetPose().YawDeg, 45.0);

	FMurimGhostCameraConfig BadCam;
	BadCam.SchemaVersion = 99;
	BadCam.DefaultBaseFlightSpeedCmPerSec = 9999.0;
	FMurimShuangjinBoundsConfig BadBounds;
	BadBounds.PlayableMaxXCm = -30000.0;
	CustomModel.Configure(BadCam, BadBounds);
	TestEqual(TEXT("T-CORE-09 Invalid SchemaVersion CamConfig falls back to 600"),
	          CustomModel.GetCameraConfig().DefaultBaseFlightSpeedCmPerSec, 600.0);
	TestEqual(TEXT("T-CORE-09 Invalid BoundsConfig falls back to 800 margin"),
	          CustomModel.GetBoundsConfig().SoftClampMarginCm, 800.0);

	// Second distinct invalid CamConfig edge case (bad FovDeg & WheelStepFactor reset GetCameraConfig to defaults)
	FMurimGhostCameraConfig BadCam2;
	BadCam2.FovDeg = 10.0;
	BadCam2.WheelStepFactor = 0.5;
	CustomModel.Configure(BadCam2, CustomBounds);
	TestEqual(TEXT("T-CORE-09 Invalid FovDeg resets GetCameraConfig FovDeg to default 75"),
	          CustomModel.GetCameraConfig().FovDeg, 75.0);
	TestEqual(TEXT("T-CORE-09 Invalid WheelStepFactor resets GetCameraConfig WheelStepFactor"),
	          CustomModel.GetCameraConfig().WheelStepFactor, 1.20);

	// Second distinct invalid BoundsConfig edge case (NaN SoftClampMarginCm falls back to default 800)
	FMurimShuangjinBoundsConfig NanBounds;
	NanBounds.SoftClampMarginCm = Nan;
	CustomModel.Configure(CustomCam, NanBounds);
	TestEqual(TEXT("T-CORE-09 NaN SoftClampMarginCm falls back GetBoundsConfig margin to 800"),
	          CustomModel.GetBoundsConfig().SoftClampMarginCm, 800.0);
	TestEqual(TEXT("T-CORE-09 Valid CamConfig preserved alongside fallback BoundsConfig"),
	          CustomModel.GetCameraConfig().DefaultBaseFlightSpeedCmPerSec, 900.0);

	// Invalid-args constructor falls back both CamConfig and BoundsConfig to defaults
	FMurimGhostCameraModel BadCtorModel(BadCam, NanBounds);
	TestEqual(TEXT("T-CORE-09 Invalid ctor CamConfig falls back to 600"),
	          BadCtorModel.GetCameraConfig().DefaultBaseFlightSpeedCmPerSec, 600.0);
	TestEqual(TEXT("T-CORE-09 Invalid ctor BoundsConfig falls back to 800"),
	          BadCtorModel.GetBoundsConfig().SoftClampMarginCm, 800.0);

	// CommitResolvedPose happy path + 2 distinct edge cases (out-of-bounds clamp, NaN/yaw-wrap & transition cancel)
	CustomModel.RequestHomeTransition();
	CustomModel.CommitResolvedPose(FMurimVec3{1000.0, 2000.0, 800.0}, 120.0, -15.0, true);
	TestTrue(TEXT("T-CORE-09 CommitResolvedPose preserves active transition"), CustomModel.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose sets Position X"), CustomModel.GetPose().PositionCm.X, 1000.0);
	CustomModel.CommitResolvedPose(FMurimVec3{999999.0, -999999.0, -500.0}, -90.0, 120.0, false);
	TestFalse(TEXT("T-CORE-09 CommitResolvedPose clears HomeTransition"), CustomModel.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps X to PlayableMaxX"), CustomModel.GetPose().PositionCm.X,
	          CustomBounds.PlayableMaxXCm);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose wraps -90 -> 270"), CustomModel.GetPose().YawDeg, 270.0);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps Pitch to MaxPitchDeg"), CustomModel.GetPose().PitchDeg,
	          CustomModel.GetCameraConfig().MaxPitchDeg);
	CustomModel.CommitResolvedPose(FMurimVec3{Nan, Nan, Nan}, Nan, Nan, false);
	TestTrue(TEXT("T-CORE-09 CommitResolvedPose NaN stays finite"),
	         FMath::IsFinite(CustomModel.GetPose().PositionCm.X) && FMath::IsFinite(CustomModel.GetPose().YawDeg) &&
	             FMath::IsFinite(CustomModel.GetPose().PitchDeg));

	// 2. SnapToHome speed clamps [<300, >1800] & transition/velocity clear
	FMurimGhostCameraModel Cam;
	Cam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	FMurimGhostCameraInput Fwd;
	Fwd.ForwardAxis = 1;
	Cam.Step(0.05, Fwd);
	Cam.RequestHomeTransition();
	TestTrue(TEXT("T-CORE-09 HomeTransition active before SnapToHome"), Cam.GetPose().bInHomeTransition);
	Cam.SnapToHome(50.0);
	TestEqual(TEXT("T-CORE-09 SnapToHome clamps <300 to 300"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 300.0);
	TestFalse(TEXT("T-CORE-09 SnapToHome clears HomeTransition"), Cam.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-09 SnapToHome zeroes VelX"), Cam.GetVelocityCmPerSec().X, 0.0);
	Cam.SnapToHome(5000.0);
	TestEqual(TEXT("T-CORE-09 SnapToHome clamps >1800 to 1800"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 1800.0);

	// 3. SetActiveSessionSpeed valid, <150, >3600
	Cam.SetActiveSessionSpeed(1234.0);
	TestEqual(TEXT("T-CORE-07 SetActiveSessionSpeed valid"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 1234.0);
	Cam.SetActiveSessionSpeed(20.0);
	TestEqual(TEXT("T-CORE-07 SetActiveSessionSpeed <150 clamped"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 150.0);
	Cam.SetActiveSessionSpeed(9000.0);
	TestEqual(TEXT("T-CORE-07 SetActiveSessionSpeed >3600 clamped"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 3600.0);

	// 4. SetPoseForTest clamping & CommitResolvedPosition min/max clamping
	Cam.SetPoseForTest(FMurimVec3{-99999.0, 99999.0, -500.0}, -30.0, 120.0);
	TestEqual(TEXT("T-CORE-09 SetPoseForTest clamps MinX"), Cam.GetPose().PositionCm.X, -25500.0);
	TestEqual(TEXT("T-CORE-09 SetPoseForTest clamps MaxY"), Cam.GetPose().PositionCm.Y, 28000.0);
	TestEqual(TEXT("T-CORE-09 SetPoseForTest clamps MinZ"), Cam.GetPose().PositionCm.Z, 95.0);
	TestTrue(TEXT("T-CORE-09 SetPoseForTest wraps Yaw -30 -> 330"),
	         FMath::IsNearlyEqual(Cam.GetPose().YawDeg, 330.0, 1e-6));
	TestEqual(TEXT("T-CORE-09 SetPoseForTest clamps Pitch +85"), Cam.GetPose().PitchDeg, 85.0);

	Cam.CommitResolvedPosition(FMurimVec3{99999.0, -99999.0, 99999.0});
	TestEqual(TEXT("T-CORE-09 CommitResolvedPosition clamps MaxX"), Cam.GetPose().PositionCm.X, 23500.0);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPosition clamps MinY"), Cam.GetPose().PositionCm.Y, -28000.0);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPosition clamps MaxZ"), Cam.GetPose().PositionCm.Z, 16000.0);

	// 5. CommitResolvedPose: clamps pose, handles bStillInHomeTransition true/false, preserves session speed
	Cam.SetActiveSessionSpeed(1500.0);
	Cam.RequestHomeTransition();
	Cam.CommitResolvedPose(FMurimVec3{50000.0, -50000.0, 50000.0}, -45.0, -120.0, true);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps X"), Cam.GetPose().PositionCm.X, 23500.0);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps Y"), Cam.GetPose().PositionCm.Y, -28000.0);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps Z"), Cam.GetPose().PositionCm.Z, 16000.0);
	TestTrue(TEXT("T-CORE-09 CommitResolvedPose wraps Yaw -45 -> 315"),
	         FMath::IsNearlyEqual(Cam.GetPose().YawDeg, 315.0, 1e-6));
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose clamps Pitch -85"), Cam.GetPose().PitchDeg, -85.0);
	TestTrue(TEXT("T-CORE-09 CommitResolvedPose keeps bInHomeTransition true"), Cam.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose preserves ActiveSessionSpeed"),
	          Cam.GetPose().ActiveSessionSpeedCmPerSec, 1500.0);

	Cam.CommitResolvedPose(FMurimVec3{1000.0, 2000.0, 3000.0}, 730.0, 20.0, false);
	TestFalse(TEXT("T-CORE-09 CommitResolvedPose clears bInHomeTransition"), Cam.GetPose().bInHomeTransition);
	TestTrue(TEXT("T-CORE-09 CommitResolvedPose wraps Yaw 730 -> 10"),
	         FMath::IsNearlyEqual(Cam.GetPose().YawDeg, 10.0, 1e-6));
	TestEqual(TEXT("T-CORE-09 CommitResolvedPose still preserves speed"),
	          Cam.GetPose().ActiveSessionSpeedCmPerSec, 1500.0);

	// 6. Step with bPaused=true, dt<=0, dt>MaxFrameDt, NaN dt/mouse/wheel, fractional wheel (+-0.5, +-1024), sensitivity clamps
	Cam.SnapToHome(600.0);
	Cam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	Cam.Step(0.05, Fwd);
	Cam.RequestHomeTransition();
	FMurimGhostCameraInput PausedIn;
	PausedIn.bPaused = true;
	PausedIn.ForwardAxis = 1;
	PausedIn.MouseDeltaXCounts = 500.0;
	PausedIn.WheelSteps = 5.0;
	const FMurimVec3 PausedPos = Cam.Step(0.05, PausedIn);
	TestEqual(TEXT("T-CORE-08 Paused Step returns unchanged X"), PausedPos.X, 0.0);
	TestEqual(TEXT("T-CORE-08 Paused Step zeroes VelX"), Cam.GetVelocityCmPerSec().X, 0.0);
	TestFalse(TEXT("T-CORE-08 Paused Step cancels HomeTransition"), Cam.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-08 Paused Step ignores wheel"), Cam.GetPose().ActiveSessionSpeedCmPerSec, 600.0);
	TestEqual(TEXT("T-CORE-08 Paused Step ignores mouse"), Cam.GetPose().YawDeg, 0.0);

	// dt<=0 and NaN dt produce zero displacement and stay finite
	const FMurimVec3 ZeroDtPos = Cam.Step(0.0, Fwd);
	const FMurimVec3 NegDtPos = Cam.Step(-0.1, Fwd);
	const FMurimVec3 NanDtPos = Cam.Step(Nan, Fwd);
	TestEqual(TEXT("T-CORE-08 dt==0 zero move"), ZeroDtPos.X, 0.0);
	TestEqual(TEXT("T-CORE-08 dt<0 zero move"), NegDtPos.X, 0.0);
	TestEqual(TEXT("T-CORE-08 dt==NaN zero move"), NanDtPos.X, 0.0);
	TestTrue(TEXT("T-CORE-08 dt==NaN finite vel"), FMath::IsFinite(Cam.GetVelocityCmPerSec().X));

	// dt > MaxFrameDtSec (0.10) clamps identically to 0.10
	FMurimGhostCameraModel ClampDtA;
	FMurimGhostCameraModel ClampDtB;
	ClampDtA.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	ClampDtB.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	const FMurimVec3 PosHugeDt = ClampDtA.Step(5.0, Fwd);
	const FMurimVec3 PosMaxDt = ClampDtB.Step(0.10, Fwd);
	TestEqual(TEXT("T-CORE-08 dt>MaxFrameDt matches 0.10 X"), PosHugeDt.X, PosMaxDt.X);
	TestEqual(TEXT("T-CORE-08 dt>MaxFrameDt matches 0.10 VelX"), ClampDtA.GetVelocityCmPerSec().X,
	          ClampDtB.GetVelocityCmPerSec().X);

	// Fractional WheelSteps (+0.5, -0.5, +1.5), NaN, and extreme +-2000 (hits +-1024 clamp)
	FMurimGhostCameraModel WheelCam;
	WheelCam.SnapToHome(600.0);
	FMurimGhostCameraInput WheelIn;
	WheelIn.WheelSteps = 0.5;
	WheelCam.Step(0.05, WheelIn);
	TestTrue(TEXT("T-CORE-07 Fractional +0.5 wheel == 660 cm/s"),
	         FMath::IsNearlyEqual(WheelCam.GetPose().ActiveSessionSpeedCmPerSec, 660.0, 1e-6));
	WheelIn.WheelSteps = -0.5;
	WheelCam.Step(0.05, WheelIn);
	TestTrue(TEXT("T-CORE-07 Fractional -0.5 wheel returns to 600 cm/s"),
	         FMath::IsNearlyEqual(WheelCam.GetPose().ActiveSessionSpeedCmPerSec, 600.0, 1e-6));
	WheelIn.WheelSteps = Nan;
	WheelCam.Step(0.05, WheelIn);
	TestTrue(TEXT("T-CORE-07 NaN wheel preserves 600 cm/s"),
	         FMath::IsNearlyEqual(WheelCam.GetPose().ActiveSessionSpeedCmPerSec, 600.0, 1e-6));
	WheelIn.WheelSteps = 2000.0;
	WheelCam.Step(0.05, WheelIn);
	TestEqual(TEXT("T-CORE-07 Extreme +2000 wheel clamped to 3600"),
	          WheelCam.GetPose().ActiveSessionSpeedCmPerSec, 3600.0);
	WheelIn.WheelSteps = -2000.0;
	WheelCam.Step(0.05, WheelIn);
	TestEqual(TEXT("T-CORE-07 Extreme -2000 wheel clamped to 150"),
	          WheelCam.GetPose().ActiveSessionSpeedCmPerSec, 150.0);

	// NaN mouse counts & sensitivity clamps (min 0.25, max 2.50)
	FMurimGhostCameraModel LookCam;
	LookCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 20.0, 5.0);
	FMurimGhostCameraInput NanLook;
	NanLook.MouseDeltaXCounts = Nan;
	NanLook.MouseDeltaYCounts = Nan;
	LookCam.Step(0.05, NanLook);
	TestEqual(TEXT("T-CORE-08 NaN MouseDeltaX preserves Yaw"), LookCam.GetPose().YawDeg, 20.0);
	TestEqual(TEXT("T-CORE-08 NaN MouseDeltaY preserves Pitch"), LookCam.GetPose().PitchDeg, 5.0);
	FMurimGhostCameraInput LowSens;
	LowSens.MouseDeltaXCounts = 100.0;
	LowSens.MouseSensitivity = 0.01; // clamps to 0.25 -> +3.5 deg
	LookCam.Step(0.05, LowSens);
	TestTrue(TEXT("T-CORE-08 Sensitivity <0.25 clamped to 0.25"),
	         FMath::IsNearlyEqual(LookCam.GetPose().YawDeg, 23.5, 1e-6));
	FMurimGhostCameraInput HighSens;
	HighSens.MouseDeltaXCounts = 100.0;
	HighSens.MouseSensitivity = 10.0; // clamps to 2.50 -> +35.0 deg
	LookCam.Step(0.05, HighSens);
	TestTrue(TEXT("T-CORE-08 Sensitivity >2.50 clamped to 2.50"),
	         FMath::IsNearlyEqual(LookCam.GetPose().YawDeg, 58.5, 1e-6));

	// 3D diagonal normalization (Forward+Right+Up magnitude == ActiveSessionSpeed, not sqrt(3)*Speed)
	FMurimGhostCameraModel DiagCam;
	DiagCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 3000.0}, 0.0, 0.0);
	FMurimGhostCameraInput DiagIn;
	DiagIn.ForwardAxis = 1;
	DiagIn.RightAxis = 1;
	DiagIn.UpAxis = 1;
	for (int32 i = 0; i < 60; ++i)
	{
		DiagCam.CommitResolvedPosition(DiagCam.Step(0.05, DiagIn));
	}
	const FMurimVec3 DiagVel = DiagCam.GetVelocityCmPerSec();
	const double DiagSpeed = FMath::Sqrt(DiagVel.X * DiagVel.X + DiagVel.Y * DiagVel.Y + DiagVel.Z * DiagVel.Z);
	TestTrue(TEXT("T-CORE-08 3D diagonal speed normalized to 600 cm/s"),
	         FMath::IsNearlyEqual(DiagSpeed, 600.0, 1.0));

	// Decel zero-snap (< 0.01 snaps to exact 0.0)
	FMurimGhostCameraInput IdleIn;
	for (int32 i = 0; i < 60; ++i)
	{
		DiagCam.CommitResolvedPosition(DiagCam.Step(0.05, IdleIn));
	}
	TestEqual(TEXT("T-CORE-13 Decel snaps VelX to exact 0.0"), DiagCam.GetVelocityCmPerSec().X, 0.0);
	TestEqual(TEXT("T-CORE-13 Decel snaps VelY to exact 0.0"), DiagCam.GetVelocityCmPerSec().Y, 0.0);
	TestEqual(TEXT("T-CORE-13 Decel snaps VelZ to exact 0.0"), DiagCam.GetVelocityCmPerSec().Z, 0.0);

	// 7. Soft-clamp taper ratio inside SoftClampMarginCm (verify displacement scales strictly proportional to T!)
	FMurimGhostCameraModel RefCam;
	RefCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	const double FullDeltaX = RefCam.Step(0.05, Fwd).X - 0.0;
	TestTrue(TEXT("T-CORE-09 Reference positive displacement > 10 cm"), FullDeltaX > 10.0);

	// Max-X soft margin (PlayableMaxX = 23500, SoftClampMargin = 800): T = 0.5 at 23100, T = 0.25 at 23300
	FMurimGhostCameraModel TaperCam;
	TaperCam.SetPoseForTest(FMurimVec3{23100.0, 0.0, 1000.0}, 0.0, 0.0);
	const double HalfTaperDeltaX = TaperCam.Step(0.05, Fwd).X - 23100.0;
	TestTrue(TEXT("T-CORE-09 Max-X soft-clamp T=0.5 tapers displacement to 0.5x"),
	         FMath::IsNearlyEqual(HalfTaperDeltaX, FullDeltaX * 0.5, 1e-6));

	TaperCam.SetPoseForTest(FMurimVec3{23300.0, 0.0, 1000.0}, 0.0, 0.0);
	const double QuarterTaperDeltaX = TaperCam.Step(0.05, Fwd).X - 23300.0;
	TestTrue(TEXT("T-CORE-09 Max-X soft-clamp T=0.25 tapers displacement to 0.25x"),
	         FMath::IsNearlyEqual(QuarterTaperDeltaX, FullDeltaX * 0.25, 1e-6));

	// Moving AWAY from Max-X boundary is NOT tapered
	FMurimGhostCameraInput BackIn;
	BackIn.ForwardAxis = -1;
	TaperCam.SetPoseForTest(FMurimVec3{23300.0, 0.0, 1000.0}, 0.0, 0.0);
	const double AwayDeltaX = TaperCam.Step(0.05, BackIn).X - 23300.0;
	TestTrue(TEXT("T-CORE-09 Moving away from Max-X margin is untapered"),
	         FMath::IsNearlyEqual(AwayDeltaX, -FullDeltaX, 1e-6));

	// Min-X soft margin (PlayableMinX = -25500, SoftClampMargin = 800): T = 0.25 at -25300
	TaperCam.SetPoseForTest(FMurimVec3{-25300.0, 0.0, 1000.0}, 0.0, 0.0);
	const double MinXTaperDeltaX = TaperCam.Step(0.05, BackIn).X - (-25300.0);
	TestTrue(TEXT("T-CORE-09 Min-X soft-clamp T=0.25 tapers displacement to -0.25x"),
	         FMath::IsNearlyEqual(MinXTaperDeltaX, -FullDeltaX * 0.25, 1e-6));

	// Vertical soft margin: default (800 >= 120 -> VertSoftMargin = 120) and custom (60 < 120 -> VertSoftMargin = 60)
	FMurimGhostCameraInput DownIn;
	DownIn.UpAxis = -1;
	RefCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 0.0, 0.0);
	const double FullDeltaZ = RefCam.Step(0.05, DownIn).Z - 1000.0;
	TaperCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 155.0}, 0.0, 0.0); // 95 + 60 -> T = 0.5 for 120 cm vert margin
	const double VertTaperDefault = TaperCam.Step(0.05, DownIn).Z - 155.0;
	TestTrue(TEXT("T-CORE-09 Default VertSoftMargin=120 tapers T=0.5"),
	         FMath::IsNearlyEqual(VertTaperDefault, FullDeltaZ * 0.5, 1e-6));

	FMurimGhostCameraModel SmallMarginCam(FMurimGhostCameraConfig{}, CustomBounds); // SoftClampMarginCm = 60
	SmallMarginCam.SetPoseForTest(FMurimVec3{0.0, 0.0, 125.0}, 0.0, 0.0); // 95 + 30 -> T = 0.5 for 60 cm vert margin
	const double VertTaperCustom = SmallMarginCam.Step(0.05, DownIn).Z - 125.0;
	TestTrue(TEXT("T-CORE-09 Custom VertSoftMargin=60 tapers T=0.5"),
	         FMath::IsNearlyEqual(VertTaperCustom, FullDeltaZ * 0.5, 1e-6));

	// 8. HasManualInput cancels HomeTransition independently via Right, Up, MouseX, MouseY + shortest-angle yaw wrap
	auto CheckCancel = [this](const TCHAR* Label, const FMurimGhostCameraInput& CancelInput)
	{
		FMurimGhostCameraModel M;
		M.SetPoseForTest(FMurimVec3{5000.0, 5000.0, 2000.0}, 90.0, 0.0);
		M.RequestHomeTransition();
		M.CommitResolvedPosition(M.Step(0.05, FMurimGhostCameraInput{}));
		TestTrue(Label, M.GetPose().bInHomeTransition);
		M.CommitResolvedPosition(M.Step(0.05, CancelInput));
		TestFalse(Label, M.GetPose().bInHomeTransition);
	};
	FMurimGhostCameraInput CancelRight;
	CancelRight.RightAxis = 1;
	CheckCancel(TEXT("T-CORE-09 RightAxis cancels HomeTransition"), CancelRight);
	FMurimGhostCameraInput CancelUp;
	CancelUp.UpAxis = -1;
	CheckCancel(TEXT("T-CORE-09 UpAxis cancels HomeTransition"), CancelUp);
	FMurimGhostCameraInput CancelMouseX;
	CancelMouseX.MouseDeltaXCounts = 1.0;
	CheckCancel(TEXT("T-CORE-09 MouseDeltaX cancels HomeTransition"), CancelMouseX);
	FMurimGhostCameraInput CancelMouseY;
	CancelMouseY.MouseDeltaYCounts = -1.0;
	CheckCancel(TEXT("T-CORE-09 MouseDeltaY cancels HomeTransition"), CancelMouseY);

	// Sub-threshold mouse noise (1e-12) does NOT cancel HomeTransition; yaw wrap 350 -> 12 takes +22 deg short arc
	FMurimGhostCameraModel WrapHome;
	WrapHome.SetPoseForTest(FMurimVec3{0.0, 0.0, 1000.0}, 350.0, 0.0);
	WrapHome.RequestHomeTransition();
	FMurimGhostCameraInput TinyNoise;
	TinyNoise.MouseDeltaXCounts = 1e-12;
	for (int32 i = 0; i < 8; ++i)
	{
		WrapHome.CommitResolvedPosition(WrapHome.Step(0.05, TinyNoise));
	}
	TestTrue(TEXT("T-CORE-09 Sub-threshold noise keeps HomeTransition active"), WrapHome.GetPose().bInHomeTransition);
	const double MidYaw = WrapHome.GetPose().YawDeg;
	TestTrue(TEXT("T-CORE-09 HomeTransition yaw wraps shortest path 350->12"), MidYaw >= 350.0 || MidYaw <= 12.0);
	// ResetMotion cancels active HomeTransition and is idempotent at rest while preserving pose
	const FMurimVec3 PreResetPos = WrapHome.GetPose().PositionCm;
	WrapHome.ResetMotion();
	TestFalse(TEXT("T-CORE-13 ResetMotion cancels active HomeTransition"), WrapHome.GetPose().bInHomeTransition);
	WrapHome.ResetMotion();
	TestFalse(TEXT("T-CORE-13 Idempotent ResetMotion at rest stays non-transitioning"),
	          WrapHome.GetPose().bInHomeTransition);
	TestEqual(TEXT("T-CORE-13 Idempotent ResetMotion preserves Position X"), WrapHome.GetPose().PositionCm.X,
	          PreResetPos.X);

	// 9. EvaluateTitleDrift: full 48s period, negative time, NaN time, and OutPitchDeg check
	FMurimVec3 Pos0, Pos48, PosNeg12, Pos36, PosNan;
	double Yaw0 = 0.0, Pitch0 = 0.0;
	double Yaw48 = 0.0, Pitch48 = 0.0;
	double YawNeg12 = 0.0, PitchNeg12 = 0.0;
	double Yaw36 = 0.0, Pitch36 = 0.0;
	double YawNan = 0.0, PitchNan = 0.0;
	Cam.EvaluateTitleDrift(0.0, Pos0, Yaw0, Pitch0);
	Cam.EvaluateTitleDrift(48.0, Pos48, Yaw48, Pitch48);
	Cam.EvaluateTitleDrift(-12.0, PosNeg12, YawNeg12, PitchNeg12);
	Cam.EvaluateTitleDrift(36.0, Pos36, Yaw36, Pitch36);
	Cam.EvaluateTitleDrift(Nan, PosNan, YawNan, PitchNan);

	TestTrue(TEXT("T-CORE-13 Title drift 48s returns to start X"), FMath::IsNearlyEqual(Pos48.X, Pos0.X, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift 48s returns to start Y"), FMath::IsNearlyEqual(Pos48.Y, Pos0.Y, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift 48s returns to start Z"), FMath::IsNearlyEqual(Pos48.Z, Pos0.Z, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift 48s returns to start Yaw"), FMath::IsNearlyEqual(Yaw48, Yaw0, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift 48s returns to start Pitch"), FMath::IsNearlyEqual(Pitch48, Pitch0, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift OutPitchDeg looks down toward harbor (-10..0 deg)"),
	         Pitch0 < -1.0 && Pitch0 > -10.0);
	TestTrue(TEXT("T-CORE-13 Title drift negative time -12s matches +36s"),
	         FMath::IsNearlyEqual(PosNeg12.Y, Pos36.Y, 1e-6) && FMath::IsNearlyEqual(YawNeg12, Yaw36, 1e-6) &&
	             FMath::IsNearlyEqual(PitchNeg12, Pitch36, 1e-6));
	TestTrue(TEXT("T-CORE-13 Title drift NaN time stays finite at midpoint"),
	         FMath::IsFinite(PosNan.X) && FMath::IsFinite(PosNan.Y) && FMath::IsFinite(PosNan.Z) &&
	             FMath::IsFinite(YawNan) && FMath::IsFinite(PitchNan) &&
	             FMath::IsNearlyEqual(PosNan.X, -24000.0, 1e-6) && FMath::IsNearlyEqual(PosNan.Y, -750.0, 1e-6));

	return !HasAnyErrors();
}

#endif // WITH_DEV_AUTOMATION_TESTS && !UE_BUILD_SHIPPING
