#include "MurimCameraModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

FMurimCameraModel::FMurimCameraModel(
	const FMurimCameraConfig& InCameraConfig,
	const FMurimValleyBoundsConfig& InBoundsConfig)
{
	Configure(InCameraConfig, InBoundsConfig);
}

void FMurimCameraModel::Configure(
	const FMurimCameraConfig& InCameraConfig,
	const FMurimValleyBoundsConfig& InBoundsConfig)
{
	CameraConfig = InCameraConfig;
	BoundsConfig = InBoundsConfig;
	MurimConfigValidator::ValidateCameraConfig(CameraConfig);
	MurimConfigValidator::ValidateValleyBounds(BoundsConfig);
	SnapToHome(0.0);
}

void FMurimCameraModel::SnapToHome(double InitialTerrainZCm)
{
	Pose.FocusXCm = MurimCoreMath::Clamp(CameraConfig.HomeFocusXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	Pose.FocusYCm = MurimCoreMath::Clamp(CameraConfig.HomeFocusYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
	Pose.FocusZCm = InitialTerrainZCm;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(CameraConfig.HomeYawDeg);
	Pose.TargetArmLengthCm = CameraConfig.HomeZoomCm;
	Pose.ArmLengthCm = CameraConfig.HomeZoomCm;
	Pose.PitchOffsetDeg = 0.0;

	bAutoTransitionActive = false;
	TransitionKind = ETransitionKind::None;
	TransitionElapsedSec = 0.0;
	RefreshDerivedPitch();
}

void FMurimCameraModel::RequestHomeTransition()
{
	bAutoTransitionActive = true;
	TransitionKind = ETransitionKind::Home;
	TransitionElapsedSec = 0.0;
	TransitionDurationSec = CameraConfig.HomeTransitionDurationSec;
	TransitionStartFocusX = Pose.FocusXCm;
	TransitionStartFocusY = Pose.FocusYCm;
	TransitionStartYawDeg = Pose.YawDeg;
	TransitionYawDeltaDeg = MurimCoreMath::ShortestAngleDeltaDeg(Pose.YawDeg, CameraConfig.HomeYawDeg);
	TransitionStartArmLength = Pose.ArmLengthCm;
	TransitionStartPitchOffset = Pose.PitchOffsetDeg;
	Pose.bAutoTransitionActive = true;
}

void FMurimCameraModel::RequestNorthReset()
{
	bAutoTransitionActive = true;
	TransitionKind = ETransitionKind::North;
	TransitionElapsedSec = 0.0;
	TransitionDurationSec = CameraConfig.NorthResetDurationSec;
	TransitionStartFocusX = Pose.FocusXCm;
	TransitionStartFocusY = Pose.FocusYCm;
	TransitionStartYawDeg = Pose.YawDeg;
	TransitionYawDeltaDeg = MurimCoreMath::ShortestAngleDeltaDeg(Pose.YawDeg, 0.0);
	TransitionStartArmLength = Pose.ArmLengthCm;
	TransitionStartPitchOffset = Pose.PitchOffsetDeg;
	Pose.bAutoTransitionActive = true;
}

void FMurimCameraModel::Step(double DeltaSeconds, const FMurimCameraInput& Input)
{
	const double FrameDt = MurimCoreMath::Clamp(DeltaSeconds, 0.0, CameraConfig.MaxFrameDtSec);

	if (bAutoTransitionActive && HasDirectControlInput(Input))
	{
		bAutoTransitionActive = false;
		TransitionKind = ETransitionKind::None;
	}

	if (bAutoTransitionActive)
	{
		StepAutoTransition(FrameDt);
	}
	else
	{
		ApplyManualControls(FrameDt, Input);
	}

	if (Input.bHasTerrainHit)
	{
		const double AlphaZ = MurimCoreMath::RationalDampAlpha(FrameDt, CameraConfig.TerrainFollowTauSec);
		Pose.FocusZCm += (Input.TargetTerrainZCm - Pose.FocusZCm) * AlphaZ;
	}

	RefreshDerivedPitch();
	Pose.bAutoTransitionActive = bAutoTransitionActive;
}

FMurimCameraPose FMurimCameraModel::EvaluateTitleOrbit(double ElapsedTitleSec, double TerrainZCm) const
{
	const double ThetaDeg = CameraConfig.TitleOrbitInitialAngleDeg
		+ CameraConfig.TitleOrbitAngularVelDegPerSec * (ElapsedTitleSec > 0.0 ? ElapsedTitleSec : 0.0);
	const double CosT = MurimCoreMath::LutCosDeg(ThetaDeg);
	const double SinT = MurimCoreMath::LutSinDeg(ThetaDeg);

	FMurimCameraPose Out;
	Out.FocusXCm = CameraConfig.TitleOrbitCenterXCm + CameraConfig.TitleOrbitRadiusXCm * CosT;
	Out.FocusYCm = CameraConfig.TitleOrbitCenterYCm + CameraConfig.TitleOrbitRadiusYCm * SinT;
	Out.FocusZCm = TerrainZCm;
	Out.YawDeg = MurimCoreMath::WrapAngle360(ThetaDeg + 180.0);
	Out.ArmLengthCm = CameraConfig.TitleOrbitArmLengthCm;
	Out.TargetArmLengthCm = CameraConfig.TitleOrbitArmLengthCm;
	Out.NormalizedZoom = MurimCoreMath::Clamp(
		(Out.ArmLengthCm - CameraConfig.MinZoomCm) / (CameraConfig.MaxZoomCm - CameraConfig.MinZoomCm),
		0.0,
		1.0);
	Out.BasePitchDeg = ComputeBasePitchDeg(Out.NormalizedZoom);
	Out.EffectivePitchDeg = CameraConfig.TitleOrbitPitchDeg;
	Out.PitchOffsetDeg = Out.EffectivePitchDeg - Out.BasePitchDeg;
	Out.bAutoTransitionActive = false;
	return Out;
}

double FMurimCameraModel::ComputeBasePitchDeg(double NormalizedZoom) const
{
	const double Z = MurimCoreMath::Clamp(NormalizedZoom, 0.0, 1.0);
	const double Smooth = Z * Z * (3.0 - 2.0 * Z);
	return CameraConfig.BasePitchShallowDeg
		+ (CameraConfig.BasePitchSteepDeg - CameraConfig.BasePitchShallowDeg) * Smooth;
}

bool FMurimCameraModel::HasDirectControlInput(const FMurimCameraInput& Input) const
{
	const bool bHasPan = (Input.ForwardAxis != 0) || (Input.RightAxis != 0)
		|| (Input.EdgePanX != 0.0) || (Input.EdgePanY != 0.0)
		|| (Input.RmbGroundHitDeltaXCm != 0.0) || (Input.RmbGroundHitDeltaYCm != 0.0);
	const bool bHasRotateTilt = (Input.YawAxis != 0) || (Input.PitchAxis != 0)
		|| (Input.MmbDeltaXPx != 0.0) || (Input.MmbDeltaYPx != 0.0);
	const bool bHasZoom = (Input.WheelDeltaNotches != 0.0);
	return bHasPan || bHasRotateTilt || bHasZoom;
}

void FMurimCameraModel::StepAutoTransition(double FrameDt)
{
	TransitionElapsedSec += FrameDt;
	const double RawT = TransitionDurationSec > 0.0
		? MurimCoreMath::Clamp(TransitionElapsedSec / TransitionDurationSec, 0.0, 1.0)
		: 1.0;
	const double Alpha = MurimCoreMath::Smoothstep01(RawT);

	Pose.YawDeg = MurimCoreMath::WrapAngle360(TransitionStartYawDeg + TransitionYawDeltaDeg * Alpha);
	if (TransitionKind == ETransitionKind::Home)
	{
		Pose.FocusXCm = MurimCoreMath::Lerp(TransitionStartFocusX, CameraConfig.HomeFocusXCm, Alpha);
		Pose.FocusYCm = MurimCoreMath::Lerp(TransitionStartFocusY, CameraConfig.HomeFocusYCm, Alpha);
		Pose.ArmLengthCm = MurimCoreMath::Lerp(TransitionStartArmLength, CameraConfig.HomeZoomCm, Alpha);
		Pose.TargetArmLengthCm = Pose.ArmLengthCm;
		Pose.PitchOffsetDeg = MurimCoreMath::Lerp(TransitionStartPitchOffset, 0.0, Alpha);
	}

	if (RawT >= 1.0)
	{
		bAutoTransitionActive = false;
		TransitionKind = ETransitionKind::None;
	}
}

void FMurimCameraModel::ApplyManualControls(double FrameDt, const FMurimCameraInput& Input)
{
	const double EffSens = MurimCoreMath::Clamp(
		Input.Sensitivity,
		CameraConfig.MinSensitivity,
		CameraConfig.MaxSensitivity);

	ApplyWheelAndPitch(FrameDt, Input, EffSens);

	// Evaluate panning against the frame-start yaw so simultaneous yaw+pan scales linearly with Sensitivity.
	ApplyPanAndPerimeterClamp(FrameDt, Input, EffSens);

	const double KeyYawDelta = static_cast<double>(Input.YawAxis) * CameraConfig.YawKeyRateDegPerSec * FrameDt * EffSens;
	const double MmbYawDelta = Input.MmbDeltaXPx * CameraConfig.MmbYawDegPerPx * EffSens;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(Pose.YawDeg + KeyYawDelta + MmbYawDelta);
}

void FMurimCameraModel::ApplyWheelAndPitch(double FrameDt, const FMurimCameraInput& Input, double EffSens)
{
	if (Input.WheelDeltaNotches != 0.0)
	{
		const double Step = Input.WheelDeltaNotches
			* (CameraConfig.WheelZoomFactor * Pose.TargetArmLengthCm + CameraConfig.WheelZoomBaseStepCm);
		Pose.TargetArmLengthCm = MurimCoreMath::Clamp(
			Pose.TargetArmLengthCm - Step,
			CameraConfig.MinZoomCm,
			CameraConfig.MaxZoomCm);

		double Remaining = Input.WheelDeltaNotches < 0.0 ? -Input.WheelDeltaNotches : Input.WheelDeltaNotches;
		int32 WholeSteps = static_cast<int32>(Remaining);
		if (WholeSteps > 32)
		{
			WholeSteps = 32;
		}
		for (int32 i = 0; i < WholeSteps; ++i)
		{
			Pose.PitchOffsetDeg *= CameraConfig.WheelPitchDecayPerNotch;
		}
		const double Frac = Remaining - static_cast<double>(static_cast<int32>(Remaining));
		if (Frac > 1e-6)
		{
			Pose.PitchOffsetDeg *= MurimCoreMath::Lerp(1.0, CameraConfig.WheelPitchDecayPerNotch, Frac);
		}
	}

	const double ZoomAlpha = MurimCoreMath::RationalDampAlpha(FrameDt, CameraConfig.ZoomSettleTauSec);
	Pose.ArmLengthCm += (Pose.TargetArmLengthCm - Pose.ArmLengthCm) * ZoomAlpha;

	const double KeyPitchDelta = static_cast<double>(Input.PitchAxis)
		* CameraConfig.ManualPitchRateDegPerSec * FrameDt * EffSens;
	const double MmbPitchDelta = -Input.MmbDeltaYPx * CameraConfig.MmbPitchDegPerPx * EffSens;
	Pose.PitchOffsetDeg += KeyPitchDelta + MmbPitchDelta;
}

void FMurimCameraModel::ApplyPanAndPerimeterClamp(double FrameDt, const FMurimCameraInput& Input, double EffSens)
{
	const double ZoomSpan = CameraConfig.MaxZoomCm - CameraConfig.MinZoomCm;
	const double NormZ = ZoomSpan > 0.0
		? MurimCoreMath::Clamp((Pose.ArmLengthCm - CameraConfig.MinZoomCm) / ZoomSpan, 0.0, 1.0)
		: 0.0;
	const double Boost = Input.bShiftHeld ? CameraConfig.ShiftBoostMultiplier : 1.0;
	const double PanSpeed = (CameraConfig.PanBaseSpeedCmPerSec + CameraConfig.PanZoomSpeedRangeCmPerSec * NormZ)
		* EffSens * Boost;

	double InFwd = static_cast<double>(Input.ForwardAxis) + Input.EdgePanY;
	double InRight = static_cast<double>(Input.RightAxis) + Input.EdgePanX;
	const double InLenSq = InFwd * InFwd + InRight * InRight;
	if (InLenSq > 1.0)
	{
		const double InvLen = 1.0 / FMath::Sqrt(InLenSq);
		InFwd *= InvLen;
		InRight *= InvLen;
	}

	const double FwdX = MurimCoreMath::LutCosDeg(Pose.YawDeg);
	const double FwdY = MurimCoreMath::LutSinDeg(Pose.YawDeg);
	const double RightX = -FwdY;
	const double RightY = FwdX;

	double DeltaX = (FwdX * InFwd + RightX * InRight) * PanSpeed * FrameDt;
	double DeltaY = (FwdY * InFwd + RightY * InRight) * PanSpeed * FrameDt;

	double DragX = -Input.RmbGroundHitDeltaXCm * EffSens;
	double DragY = -Input.RmbGroundHitDeltaYCm * EffSens;
	const double DragLenSq = DragX * DragX + DragY * DragY;
	const double MaxDrag = CameraConfig.RmbDragMaxStepCmPerFrame;
	if (DragLenSq > MaxDrag * MaxDrag)
	{
		const double Scale = MaxDrag / FMath::Sqrt(DragLenSq);
		DragX *= Scale;
		DragY *= Scale;
	}

	DeltaX += DragX;
	DeltaY += DragY;

	Pose.FocusXCm = ApplySoftAxisClamp(Pose.FocusXCm, DeltaX, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	Pose.FocusYCm = ApplySoftAxisClamp(Pose.FocusYCm, DeltaY, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
}

double FMurimCameraModel::ApplySoftAxisClamp(
	double CurrentPos,
	double ProposedDelta,
	double MinBound,
	double MaxBound) const
{
	const double Margin = BoundsConfig.SoftClampMarginCm;
	double AdjustedDelta = ProposedDelta;
	if (Margin > 0.0)
	{
		const double SoftMax = MaxBound - Margin;
		const double SoftMin = MinBound + Margin;
		if (CurrentPos > SoftMax && ProposedDelta > 0.0)
		{
			const double T = MurimCoreMath::Clamp((CurrentPos - SoftMax) / Margin, 0.0, 1.0);
			AdjustedDelta *= (1.0 - T) * (1.0 - T);
		}
		else if (CurrentPos < SoftMin && ProposedDelta < 0.0)
		{
			const double T = MurimCoreMath::Clamp((SoftMin - CurrentPos) / Margin, 0.0, 1.0);
			AdjustedDelta *= (1.0 - T) * (1.0 - T);
		}
	}
	return MurimCoreMath::Clamp(CurrentPos + AdjustedDelta, MinBound, MaxBound);
}

void FMurimCameraModel::RefreshDerivedPitch()
{
	const double ZoomSpan = CameraConfig.MaxZoomCm - CameraConfig.MinZoomCm;
	Pose.NormalizedZoom = ZoomSpan > 0.0
		? MurimCoreMath::Clamp((Pose.ArmLengthCm - CameraConfig.MinZoomCm) / ZoomSpan, 0.0, 1.0)
		: 0.0;
	Pose.BasePitchDeg = ComputeBasePitchDeg(Pose.NormalizedZoom);
	Pose.PitchOffsetDeg = MurimCoreMath::Clamp(
		Pose.PitchOffsetDeg,
		CameraConfig.HardPitchMinDeg - Pose.BasePitchDeg,
		CameraConfig.HardPitchMaxDeg - Pose.BasePitchDeg);
	Pose.EffectivePitchDeg = Pose.BasePitchDeg + Pose.PitchOffsetDeg;
}
