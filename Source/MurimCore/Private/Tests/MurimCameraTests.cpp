#include "Misc/AutomationTest.h"
#include "Math/UnrealMathUtility.h"
#include "MurimCameraModel.h"

namespace
{
	constexpr EAutomationTestFlags GMurimCameraTestFlags =
		EAutomationTestFlags::EditorContext
		| EAutomationTestFlags::ClientContext
		| EAutomationTestFlags::CommandletContext
		| EAutomationTestFlags::ProductFilter;

	int32 MeasureAccelFramesTo90Pct(double Smoothing01)
	{
		FMurimCameraModel Cam;
		FMurimCameraInput In;
		In.ForwardAxis = 1;
		In.Smoothing01 = Smoothing01;
		const double SteadyVel = 1500.0 + 13600.0 * Cam.GetPose().NormalizedZoom;
		for (int32 Step = 1; Step <= 120; ++Step)
		{
			Cam.Step(0.02, In);
			if (Cam.GetPanVelocityXCmPerSec() >= 0.90 * SteadyVel)
			{
				return Step;
			}
		}
		return 120;
	}
}

// T-CORE-07: FMurimCameraModel zoom range [1000, 32000], hard pitch clamp [-80, -15] without wind-up, and bAutoPitchOnZoom (DEC-068).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraT07Test,
	"MurimCore.Camera.T_CORE_07_ZoomPitchEnvelopeAndReturn",
	GMurimCameraTestFlags)

bool FMurimCameraT07Test::RunTest(const FString& Parameters)
{
	FMurimCameraModel Camera;

	// Sweep zoom across [1000, 32000]
	for (int32 i = 0; i < 60; ++i)
	{
		FMurimCameraInput In;
		In.WheelDeltaNotches = 1.0;
		Camera.Step(0.05, In);
		const FMurimCameraPose& Pose = Camera.GetPose();
		TestTrue(TEXT("T-CORE-07 Zoom >= 1000"), Pose.ArmLengthCm >= 1000.0 - 1e-6);
		TestTrue(TEXT("T-CORE-07 Pitch in [-80, -15]"), Pose.EffectivePitchDeg >= -80.0 && Pose.EffectivePitchDeg <= -15.0);
	}
	TestTrue(TEXT("T-CORE-07 Reaches close zoom <= 1100 cm"), Camera.GetPose().ArmLengthCm <= 1100.0);

	for (int32 i = 0; i < 80; ++i)
	{
		FMurimCameraInput In;
		In.WheelDeltaNotches = -1.0;
		Camera.Step(0.05, In);
		const FMurimCameraPose& Pose = Camera.GetPose();
		TestTrue(TEXT("T-CORE-07 Zoom <= 32000"), Pose.ArmLengthCm <= 32000.0 + 1e-6);
		TestTrue(TEXT("T-CORE-07 Pitch in [-80, -15]"), Pose.EffectivePitchDeg >= -80.0 && Pose.EffectivePitchDeg <= -15.0);
	}
	TestTrue(TEXT("T-CORE-07 Reaches overview zoom >= 31000 cm"), Camera.GetPose().ArmLengthCm >= 31000.0);

	// Sustained R tilt (shallower) for 5 seconds: verify no wind-up past -15 deg
	for (int32 i = 0; i < 100; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = 1;
		Camera.Step(0.05, In);
	}
	TestTrue(TEXT("T-CORE-07 Clamped at -15 deg"), FMath::IsNearlyEqual(Camera.GetPose().EffectivePitchDeg, -15.0, 1e-3));

	// Reversing with 1 frame of F must immediately lower pitch (proving no wind-up)
	const double PitchBeforeReverse = Camera.GetPose().EffectivePitchDeg;
	FMurimCameraInput ReverseIn;
	ReverseIn.PitchAxis = -1;
	Camera.Step(0.05, ReverseIn);
	TestTrue(TEXT("T-CORE-07 Immediate reverse without wind-up"), Camera.GetPose().EffectivePitchDeg < PitchBeforeReverse);

	// Sustained F tilt (steeper) to -80 deg and immediate reverse
	for (int32 i = 0; i < 120; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = -1;
		Camera.Step(0.05, In);
	}
	TestTrue(TEXT("T-CORE-07 Clamped at -80 deg"), FMath::IsNearlyEqual(Camera.GetPose().EffectivePitchDeg, -80.0, 1e-3));

	// bAutoPitchOnZoom = true: 16 wheel notches decay |PitchOffsetDeg| < 1.0 deg from tilted state
	Camera.SnapToHome(0.0);
	for (int32 i = 0; i < 80; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = 1;
		Camera.Step(0.05, In);
	}
	const double TiltedOffset = Camera.GetPose().PitchOffsetDeg;
	TestTrue(TEXT("T-CORE-07 Tilted offset > 10 deg before auto-pitch test"), TiltedOffset > 10.0);
	for (int32 i = 0; i < 16; ++i)
	{
		FMurimCameraInput WheelIn;
		WheelIn.WheelDeltaNotches = 1.0;
		WheelIn.bAutoPitchOnZoom = true;
		Camera.Step(0.05, WheelIn);
	}
	TestTrue(TEXT("T-CORE-07 16 wheel notches decay |PitchOffsetDeg| < 1.0 when bAutoPitchOnZoom=true"),
	         FMath::Abs(Camera.GetPose().PitchOffsetDeg) < 1.0);

	// bAutoPitchOnZoom = false: PitchOffsetDeg preserved verbatim across wheel zoom
	Camera.SnapToHome(0.0);
	for (int32 i = 0; i < 80; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = 1;
		Camera.Step(0.05, In);
	}
	const double PreservedOffset = Camera.GetTargetPitchOffsetDeg();
	for (int32 i = 0; i < 16; ++i)
	{
		FMurimCameraInput WheelIn;
		WheelIn.WheelDeltaNotches = -1.0;
		WheelIn.bAutoPitchOnZoom = false;
		Camera.Step(0.05, WheelIn);
	}
	TestTrue(TEXT("T-CORE-07 PitchOffsetDeg preserved when bAutoPitchOnZoom=false"),
	         FMath::IsNearlyEqual(Camera.GetTargetPitchOffsetDeg(), PreservedOffset, 1e-4));

	return true;
}

// T-CORE-08: Opposing axis cancellation, 2.25x Shift boost, and uniform CameraSensitivity scaling (EC-3, AC-022).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraT08Test,
	"MurimCore.Camera.T_CORE_08_OpposingAxesShiftAndSensitivity",
	GMurimCameraTestFlags)

bool FMurimCameraT08Test::RunTest(const FString& Parameters)
{
	FMurimCameraModel Camera;
	const FMurimCameraPose Initial = Camera.GetPose();

	// Opposing axes cancel to zero net movement
	FMurimCameraInput OpposingIn;
	OpposingIn.ForwardAxis = 1 + (-1);
	OpposingIn.RightAxis = 1 + (-1);
	OpposingIn.YawAxis = 1 + (-1);
	OpposingIn.PitchAxis = 1 + (-1);
	Camera.Step(0.05, OpposingIn);
	const FMurimCameraPose AfterOpposing = Camera.GetPose();
	TestEqual(TEXT("T-CORE-08 FocusX unchanged"), AfterOpposing.FocusXCm, Initial.FocusXCm);
	TestEqual(TEXT("T-CORE-08 FocusY unchanged"), AfterOpposing.FocusYCm, Initial.FocusYCm);
	TestEqual(TEXT("T-CORE-08 Yaw unchanged"), AfterOpposing.YawDeg, Initial.YawDeg);
	TestEqual(TEXT("T-CORE-08 Pitch unchanged"), AfterOpposing.EffectivePitchDeg, Initial.EffectivePitchDeg);

	// Shift boost ratio == 2.25
	FMurimCameraModel CamBase;
	FMurimCameraModel CamShift;
	FMurimCameraInput BasePan;
	BasePan.ForwardAxis = 1;
	FMurimCameraInput ShiftPan = BasePan;
	ShiftPan.bShiftHeld = true;
	CamBase.Step(0.05, BasePan);
	CamShift.Step(0.05, ShiftPan);
	const double BaseDist = CamBase.GetPose().FocusXCm - Initial.FocusXCm;
	const double ShiftDist = CamShift.GetPose().FocusXCm - Initial.FocusXCm;
	TestTrue(TEXT("T-CORE-08 Shift boost ratio == 2.25"), FMath::IsNearlyEqual(ShiftDist / BaseDist, 2.25, 1e-6));

	// Sensitivity 0.5 vs 2.0 -> 4.0x ratio across pan, RMB drag, yaw, pitch
	FMurimCameraModel CamLow;
	FMurimCameraModel CamHigh;
	FMurimCameraInput TestIn;
	TestIn.ForwardAxis = 1;
	TestIn.YawAxis = 1;
	TestIn.PitchAxis = 1;
	TestIn.RmbGroundHitDeltaYCm = -100.0;

	TestIn.Sensitivity = 0.5;
	CamLow.Step(0.05, TestIn);

	TestIn.Sensitivity = 2.0;
	CamHigh.Step(0.05, TestIn);

	const double PanRatio = (CamHigh.GetPose().FocusXCm - Initial.FocusXCm) / (CamLow.GetPose().FocusXCm - Initial.FocusXCm);
	const double DragRatio = (CamHigh.GetPose().FocusYCm - Initial.FocusYCm) / (CamLow.GetPose().FocusYCm - Initial.FocusYCm);
	const double YawRatio = CamHigh.GetPose().YawDeg / CamLow.GetPose().YawDeg;
	const double PitchRatio = (CamHigh.GetPose().EffectivePitchDeg - Initial.EffectivePitchDeg)
		/ (CamLow.GetPose().EffectivePitchDeg - Initial.EffectivePitchDeg);

	TestTrue(TEXT("T-CORE-08 Sensitivity pan ratio == 4.0"), FMath::IsNearlyEqual(PanRatio, 4.0, 1e-6));
	TestTrue(TEXT("T-CORE-08 Sensitivity drag ratio == 4.0"), FMath::IsNearlyEqual(DragRatio, 4.0, 1e-6));
	TestTrue(TEXT("T-CORE-08 Sensitivity yaw ratio == 4.0"), FMath::IsNearlyEqual(YawRatio, 4.0, 1e-6));
	TestTrue(TEXT("T-CORE-08 Sensitivity pitch ratio == 4.0"), FMath::IsNearlyEqual(PitchRatio, 4.0, 1e-6));

	return true;
}

// T-CORE-09: Soft perimeter clamp across 5000 cm margin, inward return, and auto-transition cancel (EC-1, EC-15).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraT09Test,
	"MurimCore.Camera.T_CORE_09_SoftPerimeterClampAndAutoCancel",
	GMurimCameraTestFlags)

bool FMurimCameraT09Test::RunTest(const FString& Parameters)
{
	FMurimCameraModel Camera;

	// Drive straight North (+X) into playable boundary +70000 cm
	for (int32 i = 0; i < 600; ++i)
	{
		FMurimCameraInput PanNorth;
		PanNorth.ForwardAxis = 1;
		PanNorth.bShiftHeld = true;
		Camera.Step(0.05, PanNorth);
	}
	TestTrue(TEXT("T-CORE-09 Hard stop <= 70000 cm"), Camera.GetPose().FocusXCm <= 70000.0 + 1e-6);
	TestTrue(TEXT("T-CORE-09 Reached soft margin (> 65000 cm)"), Camera.GetPose().FocusXCm > 65000.0);

	// Inward return from near perimeter settles cleanly inward
	const double XAtRim = Camera.GetPose().FocusXCm;
	for (int32 i = 0; i < 12; ++i)
	{
		FMurimCameraInput PanSouth;
		PanSouth.ForwardAxis = -1;
		Camera.Step(0.05, PanSouth);
	}
	const double InwardDist = XAtRim - Camera.GetPose().FocusXCm;
	TestTrue(TEXT("T-CORE-09 Inward return moves cleanly (> 200 cm)"), InwardDist > 200.0);

	// Home transition cancelled immediately by direct input without snap
	Camera.RequestHomeTransition();
	TestTrue(TEXT("T-CORE-09 Home transition active"), Camera.IsAutoTransitionActive());
	Camera.Step(0.10, FMurimCameraInput{});
	TestTrue(TEXT("T-CORE-09 Home transition still active mid-flight"), Camera.IsAutoTransitionActive());

	FMurimCameraInput InterruptIn;
	InterruptIn.RightAxis = 1;
	Camera.Step(0.05, InterruptIn);
	TestFalse(TEXT("T-CORE-09 Direct input cancels Home transition on same frame"), Camera.IsAutoTransitionActive());

	// North reset cancelled immediately by direct input
	Camera.RequestNorthReset();
	TestTrue(TEXT("T-CORE-09 North reset active"), Camera.IsAutoTransitionActive());
	FMurimCameraInput ZoomInterrupt;
	ZoomInterrupt.WheelDeltaNotches = 1.0;
	Camera.Step(0.05, ZoomInterrupt);
	TestFalse(TEXT("T-CORE-09 Direct zoom cancels North reset on same frame"), Camera.IsAutoTransitionActive());

	return true;
}

// T-CORE-13: C1 inertial pan/drag/rotate damping, CE-17..CE-24 controls, and instant ResetMotion() (DEC-068).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraT13Test,
	"MurimCore.Camera.T_CORE_13_SmoothInertiaAndControls",
	GMurimCameraTestFlags)

bool FMurimCameraT13Test::RunTest(const FString& Parameters)
{
	// 1. Monotonic settle-time scaling across CameraSmoothing (0.0, 0.65, 1.0)
	const int32 Frames0 = MeasureAccelFramesTo90Pct(0.0);
	const int32 FramesMid = MeasureAccelFramesTo90Pct(0.65);
	const int32 Frames1 = MeasureAccelFramesTo90Pct(1.0);
	TestTrue(TEXT("T-CORE-13 Higher CameraSmoothing increases 90%-settle time monotonically"),
	         Frames0 < FramesMid && FramesMid < Frames1);

	// 2. Anchored RMB drag release glide vs stationary hold zero-glide
	FMurimCameraModel DragCam;
	for (int32 i = 0; i < 4; ++i)
	{
		FMurimCameraInput DragIn;
		DragIn.bRmbDragActive = true;
		DragIn.RmbGroundHitDeltaXCm = -200.0;
		DragCam.Step(0.05, DragIn);
	}
	const double XAtRelease = DragCam.GetPose().FocusXCm;
	DragCam.Step(0.05, FMurimCameraInput{});
	TestTrue(TEXT("T-CORE-13 Active RMB drag release produces forward momentum glide"),
	         DragCam.GetPose().FocusXCm > XAtRelease + 10.0);

	FMurimCameraModel PauseDragCam;
	for (int32 i = 0; i < 4; ++i)
	{
		FMurimCameraInput DragIn;
		DragIn.bRmbDragActive = true;
		DragIn.RmbGroundHitDeltaXCm = -200.0;
		PauseDragCam.Step(0.05, DragIn);
	}
	for (int32 i = 0; i < 3; ++i)
	{
		FMurimCameraInput HoldStill;
		HoldStill.bRmbDragActive = true;
		PauseDragCam.Step(0.02, HoldStill);
	}
	const double XAfterHold = PauseDragCam.GetPose().FocusXCm;
	PauseDragCam.Step(0.05, FMurimCameraInput{});
	TestEqual(TEXT("T-CORE-13 Stationary >= 0.04s prior to RMB release zeros glide"),
	          PauseDragCam.GetPose().FocusXCm, XAfterHold);

	// 3. CE-17 Zoom to Cursor ON vs OFF
	FMurimCameraModel CursorCamOn;
	FMurimCameraModel CursorCamOff;
	FMurimCameraInput CursorZoomIn;
	CursorZoomIn.WheelDeltaNotches = 4.0;
	CursorZoomIn.bHasCursorGroundHit = true;
	CursorZoomIn.CursorWorldXCm = 12000.0;
	CursorZoomIn.CursorWorldYCm = 8000.0;
	CursorZoomIn.bZoomToCursor = true;
	CursorCamOn.Step(0.05, CursorZoomIn);
	CursorZoomIn.bZoomToCursor = false;
	CursorCamOff.Step(0.05, CursorZoomIn);
	TestTrue(TEXT("T-CORE-13 Zoom to Cursor ON shifts focus toward cursor target"),
	         CursorCamOn.GetPose().FocusXCm > -15000.0 && CursorCamOn.GetPose().FocusYCm > 0.0);
	TestEqual(TEXT("T-CORE-13 Zoom to Cursor OFF leaves FocusX unchanged"), CursorCamOff.GetPose().FocusXCm, -15000.0);
	TestEqual(TEXT("T-CORE-13 Zoom to Cursor OFF leaves FocusY unchanged"), CursorCamOff.GetPose().FocusYCm, 0.0);

	// 4. CE-18 Keyboard zoom & CE-20 Ctrl+Wheel pitch + T tilt reset
	FMurimCameraModel KeyCam;
	FMurimCameraInput KeyZoomIn;
	KeyZoomIn.KeyboardZoomAxis = 1.0;
	KeyCam.Step(0.05, KeyZoomIn);
	const double ArmAfterKey = KeyCam.GetPose().ArmLengthCm;
	TestTrue(TEXT("T-CORE-13 Keyboard zoom reduces arm length"), ArmAfterKey < 9500.0);

	FMurimCameraInput CtrlPitchIn;
	CtrlPitchIn.CtrlWheelPitchNotches = 2.0;
	for (int32 i = 0; i < 10; ++i)
	{
		KeyCam.Step(0.05, CtrlPitchIn);
		CtrlPitchIn.CtrlWheelPitchNotches = 0.0;
	}
	TestTrue(TEXT("T-CORE-13 Ctrl+Wheel tilts pitch without changing target arm"),
	         KeyCam.GetPose().PitchOffsetDeg > 3.0);
	KeyCam.RequestTiltReset();
	for (int32 i = 0; i < 12; ++i)
	{
		KeyCam.Step(0.05, FMurimCameraInput{});
	}
	TestTrue(TEXT("T-CORE-13 T tilt reset returns PitchOffsetDeg to 0"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().PitchOffsetDeg, 0.0, 1e-3));

	// 5. CE-21 [ / ] +-45 deg yaw steps land on exact 45 deg multiples
	KeyCam.RequestYawStep45(1);
	for (int32 i = 0; i < 10; ++i)
	{
		KeyCam.Step(0.05, FMurimCameraInput{});
	}
	TestTrue(TEXT("T-CORE-13 Yaw step +45 lands on 45.0 deg"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().YawDeg, 45.0, 1e-4));
	KeyCam.RequestYawStep45(-1);
	for (int32 i = 0; i < 10; ++i)
	{
		KeyCam.Step(0.05, FMurimCameraInput{});
	}
	TestTrue(TEXT("T-CORE-13 Yaw step -45 returns to 0.0 deg"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().YawDeg, 0.0, 1e-4));

	// 6. CE-22 FocusGlide & CE-23 BookmarkRecall
	KeyCam.RequestFocusGlide(25000.0, -12000.0);
	for (int32 i = 0; i < 15; ++i)
	{
		KeyCam.Step(0.05, FMurimCameraInput{});
	}
	TestTrue(TEXT("T-CORE-13 FocusGlide reaches target X"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().FocusXCm, 25000.0, 1.0));
	TestTrue(TEXT("T-CORE-13 FocusGlide reaches target Y"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().FocusYCm, -12000.0, 1.0));

	FMurimCameraBookmark Mark{34000.0, -22000.0, 235.0, 8200.0, 6.0, true};
	KeyCam.RequestBookmarkTransition(Mark);
	for (int32 i = 0; i < 20; ++i)
	{
		KeyCam.Step(0.05, FMurimCameraInput{});
	}
	TestTrue(TEXT("T-CORE-13 Bookmark recall reaches X"), FMath::IsNearlyEqual(KeyCam.GetPose().FocusXCm, 34000.0, 1.0));
	TestTrue(TEXT("T-CORE-13 Bookmark recall reaches ArmLength"),
	         FMath::IsNearlyEqual(KeyCam.GetPose().ArmLengthCm, 8200.0, 1.0));

	FMurimCameraBookmark OverPitchMark{0.0, 0.0, 0.0, 9500.0, 90.0, true};
	KeyCam.RequestBookmarkTransition(OverPitchMark);
	KeyCam.Step(0.25, FMurimCameraInput{});
	TestTrue(TEXT("T-CORE-13 Bookmark transition clamps mid-flight pitch within hard ceiling"),
	         KeyCam.GetPose().EffectivePitchDeg <= -15.0 + 1e-4);

	// 7. CE-24 Orbit/tilt inversion & EC-5 ResetMotion()
	FMurimCameraModel InvCam;
	FMurimCameraInput InvIn;
	InvIn.MmbDeltaXPx = 20.0;
	InvIn.MmbDeltaYPx = 20.0;
	InvIn.bInvertOrbitYaw = true;
	InvIn.bInvertPitchTilt = true;
	InvCam.Step(0.05, InvIn);
	TestTrue(TEXT("T-CORE-13 bInvertOrbitYaw reverses horizontal orbit"), InvCam.GetPose().YawDeg > 180.0);
	TestTrue(TEXT("T-CORE-13 bInvertPitchTilt reverses vertical tilt"), InvCam.GetPose().PitchOffsetDeg > 0.0);

	FMurimCameraModel ResetCam;
	FMurimCameraInput SprintIn;
	SprintIn.ForwardAxis = 1;
	SprintIn.bShiftHeld = true;
	for (int32 i = 0; i < 10; ++i)
	{
		ResetCam.Step(0.05, SprintIn);
	}
	TestTrue(TEXT("T-CORE-13 Non-zero pan velocity while sprinting"), ResetCam.GetPanVelocityXCmPerSec() > 100.0);
	ResetCam.ResetMotion();
	const FMurimCameraPose PoseAtReset = ResetCam.GetPose();
	ResetCam.Step(0.05, FMurimCameraInput{});
	TestEqual(TEXT("T-CORE-13 ResetMotion zeroes PanVelX"), ResetCam.GetPanVelocityXCmPerSec(), 0.0);
	TestEqual(TEXT("T-CORE-13 ResetMotion yields zero post-reset drift"), ResetCam.GetPose().FocusXCm, PoseAtReset.FocusXCm);

	return true;
}
