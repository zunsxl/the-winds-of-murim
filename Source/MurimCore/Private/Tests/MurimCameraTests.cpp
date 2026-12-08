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
}

// T-CORE-07: FMurimCameraModel zoom range, hard pitch clamp [-72, -22] without wind-up, and 8-notch wheel return (AC-007).
IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FMurimCameraT07Test,
	"MurimCore.Camera.T_CORE_07_ZoomPitchEnvelopeAndReturn",
	GMurimCameraTestFlags)

bool FMurimCameraT07Test::RunTest(const FString& Parameters)
{
	FMurimCameraModel Camera;

	// Sweep zoom across [1800, 16000]
	for (int32 i = 0; i < 40; ++i)
	{
		FMurimCameraInput In;
		In.WheelDeltaNotches = 1.0;
		Camera.Step(0.05, In);
		const FMurimCameraPose& Pose = Camera.GetPose();
		TestTrue(TEXT("T-CORE-07 Zoom >= 1800"), Pose.ArmLengthCm >= 1800.0 - 1e-6);
		TestTrue(TEXT("T-CORE-07 Pitch in [-72, -22]"), Pose.EffectivePitchDeg >= -72.0 && Pose.EffectivePitchDeg <= -22.0);
	}

	for (int32 i = 0; i < 60; ++i)
	{
		FMurimCameraInput In;
		In.WheelDeltaNotches = -1.0;
		Camera.Step(0.05, In);
		const FMurimCameraPose& Pose = Camera.GetPose();
		TestTrue(TEXT("T-CORE-07 Zoom <= 16000"), Pose.ArmLengthCm <= 16000.0 + 1e-6);
		TestTrue(TEXT("T-CORE-07 Pitch in [-72, -22]"), Pose.EffectivePitchDeg >= -72.0 && Pose.EffectivePitchDeg <= -22.0);
	}

	// Sustained R tilt (shallower) for 5 seconds: verify no wind-up past -22 deg
	for (int32 i = 0; i < 100; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = 1;
		Camera.Step(0.05, In);
	}
	TestTrue(TEXT("T-CORE-07 Clamped at -22 deg"), FMath::IsNearlyEqual(Camera.GetPose().EffectivePitchDeg, -22.0, 1e-4));

	// Reversing with 1 frame of F must immediately lower pitch (proving no wind-up)
	FMurimCameraInput ReverseIn;
	ReverseIn.PitchAxis = -1;
	Camera.Step(0.05, ReverseIn);
	TestTrue(TEXT("T-CORE-07 Immediate reverse without wind-up"), Camera.GetPose().EffectivePitchDeg < -22.0);

	// 8 wheel notches decay |PitchOffsetDeg| < 1.0 deg
	for (int32 i = 0; i < 100; ++i)
	{
		FMurimCameraInput In;
		In.PitchAxis = 1;
		Camera.Step(0.05, In);
	}
	for (int32 i = 0; i < 8; ++i)
	{
		FMurimCameraInput WheelIn;
		WheelIn.WheelDeltaNotches = 1.0;
		Camera.Step(0.05, WheelIn);
	}
	TestTrue(TEXT("T-CORE-07 8 wheel notches decay |PitchOffsetDeg| < 1.0"), FMath::Abs(Camera.GetPose().PitchOffsetDeg) < 1.0);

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

// T-CORE-09: Soft perimeter clamp across 5000 cm margin, undamped inward return, and auto-transition cancel (EC-1, EC-15).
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

	// Undamped inward return from near perimeter
	const double XAtRim = Camera.GetPose().FocusXCm;
	FMurimCameraInput PanSouth;
	PanSouth.ForwardAxis = -1;
	Camera.Step(0.05, PanSouth);
	const double InwardStep = XAtRim - Camera.GetPose().FocusXCm;
	TestTrue(TEXT("T-CORE-09 Inward return is undamped (> 200 cm)"), InwardStep > 200.0);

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
