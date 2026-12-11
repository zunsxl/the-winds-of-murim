#include "MurimCameraModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

namespace
{
double ComputeSmoothingScale(double Smoothing01)
{
	return 0.20 + 1.40 * MurimCoreMath::Clamp(Smoothing01, 0.0, 1.0);
}

void DecayPitchOffsetByNotches(double& InOutOffset, double NotchesAbs, double DecayPerNotch)
{
	const double ClampedNotches = MurimCoreMath::Clamp(NotchesAbs, 0.0, 32.0);
	const int32 WholeSteps = static_cast<int32>(ClampedNotches);
	for (int32 Idx = 0; Idx < WholeSteps; ++Idx)
	{
		InOutOffset *= DecayPerNotch;
	}
	const double Frac = ClampedNotches - static_cast<double>(WholeSteps);
	if (Frac > 1e-6)
	{
		InOutOffset *= MurimCoreMath::Lerp(1.0, DecayPerNotch, Frac);
	}
}

double ComputeNormalizedZoom(double ArmLengthCm, double MinZoomCm, double MaxZoomCm)
{
	const double ZoomSpan = MaxZoomCm - MinZoomCm;
	return ZoomSpan > 0.0 ? MurimCoreMath::Clamp((ArmLengthCm - MinZoomCm) / ZoomSpan, 0.0, 1.0) : 0.0;
}
} // namespace

FMurimCameraModel::FMurimCameraModel(const FMurimCameraConfig& InCameraConfig,
                                     const FMurimValleyBoundsConfig& InBoundsConfig)
{
	Configure(InCameraConfig, InBoundsConfig);
}

void FMurimCameraModel::Configure(const FMurimCameraConfig& InCameraConfig,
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
	Pose.FocusXCm =
	    MurimCoreMath::Clamp(CameraConfig.HomeFocusXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	Pose.FocusYCm =
	    MurimCoreMath::Clamp(CameraConfig.HomeFocusYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
	Pose.FocusZCm = InitialTerrainZCm;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(CameraConfig.HomeYawDeg);
	Pose.TargetArmLengthCm = CameraConfig.HomeZoomCm;
	Pose.ArmLengthCm = CameraConfig.HomeZoomCm;
	Pose.PitchOffsetDeg = 0.0;

	bAutoTransitionActive = false;
	TransitionKind = ETransitionKind::None;
	TransitionElapsedSec = 0.0;
	ResetMotion();
	RefreshDerivedPitch();
}

void FMurimCameraModel::ResetMotion()
{
	PanVelXCmPerSec = 0.0;
	PanVelYCmPerSec = 0.0;
	DragVelXCmPerSec = 0.0;
	DragVelYCmPerSec = 0.0;
	LastDragVelXCmPerSec = 0.0;
	LastDragVelYCmPerSec = 0.0;
	DragStationarySec = 0.0;
	bPrevRmbDragActive = false;
	TargetYawDeltaDeg = 0.0;
	TargetPitchOffsetDeg = Pose.PitchOffsetDeg;
	Pose.TargetArmLengthCm = Pose.ArmLengthCm;
}

void FMurimCameraModel::BeginTransition(ETransitionKind Kind, double DurationSec, double TargetYawDeg)
{
	bAutoTransitionActive = true;
	TransitionKind = Kind;
	TransitionElapsedSec = 0.0;
	TransitionDurationSec = DurationSec;
	TransitionStartFocusX = Pose.FocusXCm;
	TransitionStartFocusY = Pose.FocusYCm;
	TransitionTargetFocusX = Pose.FocusXCm;
	TransitionTargetFocusY = Pose.FocusYCm;
	TransitionStartYawDeg = Pose.YawDeg;
	TransitionTargetYawDeg = MurimCoreMath::WrapAngle360(TargetYawDeg);
	TransitionYawDeltaDeg = MurimCoreMath::ShortestAngleDeltaDeg(Pose.YawDeg, TransitionTargetYawDeg);
	TransitionStartArmLength = Pose.ArmLengthCm;
	TransitionTargetArmLength = Pose.ArmLengthCm;
	TransitionStartPitchOffset = Pose.PitchOffsetDeg;
	TransitionTargetPitchOffset = Pose.PitchOffsetDeg;
	Pose.bAutoTransitionActive = true;
}

void FMurimCameraModel::RequestHomeTransition()
{
	BeginTransition(ETransitionKind::Home, CameraConfig.HomeTransitionDurationSec, CameraConfig.HomeYawDeg);
	TransitionTargetFocusX =
	    MurimCoreMath::Clamp(CameraConfig.HomeFocusXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	TransitionTargetFocusY =
	    MurimCoreMath::Clamp(CameraConfig.HomeFocusYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
	TransitionTargetArmLength = CameraConfig.HomeZoomCm;
	TransitionTargetPitchOffset = 0.0;
}

void FMurimCameraModel::RequestNorthReset()
{
	BeginTransition(ETransitionKind::North, CameraConfig.NorthResetDurationSec, 0.0);
}

void FMurimCameraModel::RequestYawStep45(int32 Direction)
{
	if (Direction == 0)
	{
		return;
	}
	const double Step = CameraConfig.YawSnapStepDeg;
	const double BaseYaw =
	    (bAutoTransitionActive && TransitionKind == ETransitionKind::YawStep45) ? TransitionTargetYawDeg : Pose.YawDeg;
	const double SignedStep = (Direction > 0) ? Step : -Step;
	const double SnappedSteps = FMath::RoundToDouble((BaseYaw + SignedStep) / Step);
	const double TargetYaw = MurimCoreMath::WrapAngle360(SnappedSteps * Step);
	BeginTransition(ETransitionKind::YawStep45, CameraConfig.YawSnapDurationSec, TargetYaw);
}

void FMurimCameraModel::RequestTiltReset()
{
	BeginTransition(ETransitionKind::TiltReset, CameraConfig.YawSnapDurationSec, Pose.YawDeg);
	TransitionTargetPitchOffset = 0.0;
}

void FMurimCameraModel::RequestFocusGlide(double TargetXCm, double TargetYCm)
{
	BeginTransition(ETransitionKind::FocusGlide, CameraConfig.FocusGlideDurationSec, Pose.YawDeg);
	TransitionTargetFocusX =
	    MurimCoreMath::Clamp(TargetXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	TransitionTargetFocusY =
	    MurimCoreMath::Clamp(TargetYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
}

void FMurimCameraModel::RequestBookmarkTransition(const FMurimCameraBookmark& Bookmark)
{
	if (!Bookmark.bValid)
	{
		return;
	}
	BeginTransition(ETransitionKind::BookmarkRecall, CameraConfig.BookmarkTransitionDurationSec, Bookmark.YawDeg);
	TransitionTargetFocusX =
	    MurimCoreMath::Clamp(Bookmark.FocusXCm, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	TransitionTargetFocusY =
	    MurimCoreMath::Clamp(Bookmark.FocusYCm, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
	TransitionTargetArmLength =
	    MurimCoreMath::Clamp(Bookmark.ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	const double TargetNormZ =
	    ComputeNormalizedZoom(TransitionTargetArmLength, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	const double TargetBasePitch = ComputeBasePitchDeg(TargetNormZ);
	TransitionTargetPitchOffset = MurimCoreMath::Clamp(Bookmark.PitchOffsetDeg,
	                                                   CameraConfig.HardPitchMinDeg - TargetBasePitch,
	                                                   CameraConfig.HardPitchMaxDeg - TargetBasePitch);
}

bool FMurimCameraModel::TransitionAffectsFocus(ETransitionKind Kind)
{
	return Kind == ETransitionKind::Home || Kind == ETransitionKind::FocusGlide ||
	       Kind == ETransitionKind::BookmarkRecall;
}

bool FMurimCameraModel::TransitionAffectsYaw(ETransitionKind Kind)
{
	return Kind == ETransitionKind::Home || Kind == ETransitionKind::North ||
	       Kind == ETransitionKind::YawStep45 || Kind == ETransitionKind::BookmarkRecall;
}

bool FMurimCameraModel::TransitionAffectsZoom(ETransitionKind Kind)
{
	return Kind == ETransitionKind::Home || Kind == ETransitionKind::BookmarkRecall;
}

bool FMurimCameraModel::TransitionAffectsPitch(ETransitionKind Kind)
{
	return Kind == ETransitionKind::Home || Kind == ETransitionKind::TiltReset ||
	       Kind == ETransitionKind::BookmarkRecall;
}

void FMurimCameraModel::CancelAutoTransitionWithContinuity()
{
	if (TransitionAffectsFocus(TransitionKind) && TransitionDurationSec > 1e-6)
	{
		const double T = MurimCoreMath::Clamp(TransitionElapsedSec / TransitionDurationSec, 0.0, 1.0);
		const double Deriv = 30.0 * T * T * (1.0 - T) * (1.0 - T) / TransitionDurationSec;
		PanVelXCmPerSec = (TransitionTargetFocusX - TransitionStartFocusX) * Deriv;
		PanVelYCmPerSec = (TransitionTargetFocusY - TransitionStartFocusY) * Deriv;
	}
	bAutoTransitionActive = false;
	TransitionKind = ETransitionKind::None;
	Pose.TargetArmLengthCm = Pose.ArmLengthCm;
	TargetPitchOffsetDeg = Pose.PitchOffsetDeg;
	TargetYawDeltaDeg = 0.0;
}

void FMurimCameraModel::Step(double DeltaSeconds, const FMurimCameraInput& Input)
{
	const double FrameDt = MurimCoreMath::Clamp(DeltaSeconds, 0.0, CameraConfig.MaxFrameDtSec);

	if (bAutoTransitionActive && HasDirectControlInput(Input))
	{
		CancelAutoTransitionWithContinuity();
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
	const double ThetaDeg =
	    CameraConfig.TitleOrbitInitialAngleDeg +
	    CameraConfig.TitleOrbitAngularVelDegPerSec * (ElapsedTitleSec > 0.0 ? ElapsedTitleSec : 0.0);
	const double CosT = MurimCoreMath::LutCosDeg(ThetaDeg);
	const double SinT = MurimCoreMath::LutSinDeg(ThetaDeg);

	FMurimCameraPose Out;
	Out.FocusXCm = CameraConfig.TitleOrbitCenterXCm + CameraConfig.TitleOrbitRadiusXCm * CosT;
	Out.FocusYCm = CameraConfig.TitleOrbitCenterYCm + CameraConfig.TitleOrbitRadiusYCm * SinT;
	Out.FocusZCm = TerrainZCm;
	Out.YawDeg = MurimCoreMath::WrapAngle360(ThetaDeg + 180.0);
	Out.ArmLengthCm = CameraConfig.TitleOrbitArmLengthCm;
	Out.TargetArmLengthCm = CameraConfig.TitleOrbitArmLengthCm;
	Out.NormalizedZoom =
	    ComputeNormalizedZoom(Out.ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	Out.BasePitchDeg = ComputeBasePitchDeg(Out.NormalizedZoom);
	Out.EffectivePitchDeg = CameraConfig.TitleOrbitPitchDeg;
	Out.PitchOffsetDeg = Out.EffectivePitchDeg - Out.BasePitchDeg;
	Out.bAutoTransitionActive = false;
	return Out;
}

double FMurimCameraModel::ComputeBasePitchDeg(double NormalizedZoom) const
{
	const double Smooth = MurimCoreMath::Smoothstep01(NormalizedZoom);
	return MurimCoreMath::Lerp(CameraConfig.BasePitchShallowDeg, CameraConfig.BasePitchSteepDeg, Smooth);
}

bool FMurimCameraModel::HasDirectControlInput(const FMurimCameraInput& Input) const
{
	const bool bHasPan = (Input.ForwardAxis != 0) || (Input.RightAxis != 0) || (Input.EdgePanX != 0.0) ||
	                     (Input.EdgePanY != 0.0) || (Input.RmbGroundHitDeltaXCm != 0.0) ||
	                     (Input.RmbGroundHitDeltaYCm != 0.0);
	const bool bHasRotateTilt = (Input.YawAxis != 0) || (Input.PitchAxis != 0) || (Input.MmbDeltaXPx != 0.0) ||
	                            (Input.MmbDeltaYPx != 0.0) || (Input.CtrlWheelPitchNotches != 0.0);
	const bool bHasZoom =
	    (Input.WheelDeltaNotches != 0.0) || (Input.KeyboardZoomAxis != 0.0) || (Input.AltRmbZoomDeltaPx != 0.0);
	return bHasPan || bHasRotateTilt || bHasZoom;
}

void FMurimCameraModel::StepAutoTransition(double FrameDt)
{
	TransitionElapsedSec += FrameDt;
	const double RawT = TransitionDurationSec > 0.0
	                        ? MurimCoreMath::Clamp(TransitionElapsedSec / TransitionDurationSec, 0.0, 1.0)
	                        : 1.0;
	const double Alpha = MurimCoreMath::Smootherstep01(RawT);

	if (TransitionAffectsYaw(TransitionKind))
	{
		Pose.YawDeg = MurimCoreMath::WrapAngle360(TransitionStartYawDeg + TransitionYawDeltaDeg * Alpha);
	}
	if (TransitionAffectsFocus(TransitionKind))
	{
		Pose.FocusXCm = MurimCoreMath::Lerp(TransitionStartFocusX, TransitionTargetFocusX, Alpha);
		Pose.FocusYCm = MurimCoreMath::Lerp(TransitionStartFocusY, TransitionTargetFocusY, Alpha);
	}
	if (TransitionAffectsZoom(TransitionKind))
	{
		Pose.ArmLengthCm = MurimCoreMath::Lerp(TransitionStartArmLength, TransitionTargetArmLength, Alpha);
		Pose.TargetArmLengthCm = Pose.ArmLengthCm;
	}
	if (TransitionAffectsPitch(TransitionKind))
	{
		Pose.PitchOffsetDeg = MurimCoreMath::Lerp(TransitionStartPitchOffset, TransitionTargetPitchOffset, Alpha);
		TargetPitchOffsetDeg = Pose.PitchOffsetDeg;
	}

	if (RawT >= 1.0)
	{
		bAutoTransitionActive = false;
		TransitionKind = ETransitionKind::None;
		PanVelXCmPerSec = 0.0;
		PanVelYCmPerSec = 0.0;
		DragVelXCmPerSec = 0.0;
		DragVelYCmPerSec = 0.0;
	}
}

void FMurimCameraModel::ApplyManualControls(double FrameDt, const FMurimCameraInput& Input)
{
	const double EffSens =
	    MurimCoreMath::Clamp(Input.Sensitivity, CameraConfig.MinSensitivity, CameraConfig.MaxSensitivity);
	const double SmoothScale = ComputeSmoothingScale(Input.Smoothing01);
	const double RotAlpha = MurimCoreMath::RationalDampAlpha(FrameDt, CameraConfig.RotateSmoothTauSec * SmoothScale);

	ApplyZoomControls(FrameDt, Input, EffSens);
	ApplyPitchControls(FrameDt, Input, EffSens, RotAlpha);

	// Evaluate panning against frame-start yaw so simultaneous yaw+pan scales linearly with Sensitivity.
	ApplyPanAndPerimeterClamp(FrameDt, Input, EffSens, SmoothScale);
	ApplyYawControls(FrameDt, Input, EffSens, RotAlpha);
}

void FMurimCameraModel::ApplyZoomControls(double FrameDt, const FMurimCameraInput& Input, double EffSens)
{
	const double KeyBoost = Input.bShiftHeld ? 1.75 : 1.0;
	const double KeyboardNotches =
	    Input.KeyboardZoomAxis * CameraConfig.KeyboardZoomNotchesPerSec * FrameDt * KeyBoost;
	const double AltRmbNotches = -Input.AltRmbZoomDeltaPx * CameraConfig.AltRmbZoomNotchesPerPx * EffSens;
	const double EffectiveZoomNotches = Input.WheelDeltaNotches + KeyboardNotches + AltRmbNotches;

	if (EffectiveZoomNotches != 0.0)
	{
		const double PrevTargetArm = Pose.TargetArmLengthCm;
		const double Step =
		    EffectiveZoomNotches * (CameraConfig.WheelZoomFactor * PrevTargetArm + CameraConfig.WheelZoomBaseStepCm);
		const double NextTargetArm =
		    MurimCoreMath::Clamp(PrevTargetArm - Step, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
		Pose.TargetArmLengthCm = NextTargetArm;

		if (Input.bZoomToCursor && Input.bHasCursorGroundHit && PrevTargetArm > 1.0)
		{
			const double RawContraction =
			    ((PrevTargetArm - NextTargetArm) / PrevTargetArm) * CameraConfig.ZoomToCursorStrength;
			const double Contraction = MurimCoreMath::Clamp(RawContraction, -0.65, 0.65);
			const double ShiftX = (Input.CursorWorldXCm - Pose.FocusXCm) * Contraction;
			const double ShiftY = (Input.CursorWorldYCm - Pose.FocusYCm) * Contraction;
			Pose.FocusXCm =
			    ApplySoftAxisClamp(Pose.FocusXCm, ShiftX, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
			Pose.FocusYCm =
			    ApplySoftAxisClamp(Pose.FocusYCm, ShiftY, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
		}

		if (Input.bAutoPitchOnZoom)
		{
			const double AbsNotches = EffectiveZoomNotches < 0.0 ? -EffectiveZoomNotches : EffectiveZoomNotches;
			DecayPitchOffsetByNotches(TargetPitchOffsetDeg, AbsNotches, CameraConfig.WheelPitchDecayPerNotch);
		}
	}

	const double ZoomAlpha = MurimCoreMath::RationalDampAlpha(FrameDt, CameraConfig.ZoomSettleTauSec);
	Pose.ArmLengthCm += (Pose.TargetArmLengthCm - Pose.ArmLengthCm) * ZoomAlpha;
}

void FMurimCameraModel::ApplyPitchControls(double FrameDt, const FMurimCameraInput& Input, double EffSens,
                                           double RotAlpha)
{
	const double NormZ = ComputeNormalizedZoom(Pose.ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	const double CurrentBasePitch = ComputeBasePitchDeg(NormZ);

	const double TiltSign = Input.bInvertPitchTilt ? -1.0 : 1.0;
	const double KeyPitchDelta =
	    static_cast<double>(Input.PitchAxis) * CameraConfig.ManualPitchRateDegPerSec * FrameDt * EffSens;
	const double MmbPitchDelta = -Input.MmbDeltaYPx * CameraConfig.MmbPitchDegPerPx * EffSens * TiltSign;
	const double CtrlWheelDelta = Input.CtrlWheelPitchNotches * CameraConfig.CtrlWheelPitchDegPerNotch * TiltSign;

	TargetPitchOffsetDeg = MurimCoreMath::Clamp(
	    TargetPitchOffsetDeg + KeyPitchDelta + MmbPitchDelta + CtrlWheelDelta,
	    CameraConfig.HardPitchMinDeg - CurrentBasePitch,
	    CameraConfig.HardPitchMaxDeg - CurrentBasePitch);
	Pose.PitchOffsetDeg += (TargetPitchOffsetDeg - Pose.PitchOffsetDeg) * RotAlpha;
}

void FMurimCameraModel::ApplyYawControls(double FrameDt, const FMurimCameraInput& Input, double EffSens,
                                         double RotAlpha)
{
	const double OrbitSign = Input.bInvertOrbitYaw ? -1.0 : 1.0;
	const double KeyYawDelta =
	    static_cast<double>(Input.YawAxis) * CameraConfig.YawKeyRateDegPerSec * FrameDt * EffSens;
	const double MmbYawDelta = Input.MmbDeltaXPx * CameraConfig.MmbYawDegPerPx * EffSens * OrbitSign;
	TargetYawDeltaDeg += KeyYawDelta + MmbYawDelta;

	const double StepYaw = TargetYawDeltaDeg * RotAlpha;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(Pose.YawDeg + StepYaw);
	TargetYawDeltaDeg -= StepYaw;
}

FMurimVec2 FMurimCameraModel::ComputeDragStepAndMomentum(double FrameDt, const FMurimCameraInput& Input,
                                                         double EffSens, double SmoothScale)
{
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

	if (Input.bRmbDragActive)
	{
		if (DragLenSq > 1e-8 && FrameDt > 1e-6)
		{
			LastDragVelXCmPerSec = DragX / FrameDt;
			LastDragVelYCmPerSec = DragY / FrameDt;
			DragStationarySec = 0.0;
		}
		else
		{
			DragStationarySec += FrameDt;
			if (DragStationarySec >= 0.04)
			{
				LastDragVelXCmPerSec = 0.0;
				LastDragVelYCmPerSec = 0.0;
			}
		}
		DragVelXCmPerSec = 0.0;
		DragVelYCmPerSec = 0.0;
	}
	else if (bPrevRmbDragActive)
	{
		const double Glide = (DragStationarySec < 0.04) ? CameraConfig.DragReleaseGlideScale : 0.0;
		DragVelXCmPerSec = LastDragVelXCmPerSec * Glide;
		DragVelYCmPerSec = LastDragVelYCmPerSec * Glide;
		LastDragVelXCmPerSec = 0.0;
		LastDragVelYCmPerSec = 0.0;
		DragStationarySec = 0.0;
	}
	else
	{
		const double DragAlpha =
		    MurimCoreMath::RationalDampAlpha(FrameDt, CameraConfig.DragMomentumTauSec * SmoothScale);
		DragVelXCmPerSec += (0.0 - DragVelXCmPerSec) * DragAlpha;
		DragVelYCmPerSec += (0.0 - DragVelYCmPerSec) * DragAlpha;
		if ((DragVelXCmPerSec * DragVelXCmPerSec + DragVelYCmPerSec * DragVelYCmPerSec) < 1e-4)
		{
			DragVelXCmPerSec = 0.0;
			DragVelYCmPerSec = 0.0;
		}
	}

	bPrevRmbDragActive = Input.bRmbDragActive;
	return FMurimVec2{DragX + DragVelXCmPerSec * FrameDt, DragY + DragVelYCmPerSec * FrameDt};
}

void FMurimCameraModel::ApplyPanAndPerimeterClamp(double FrameDt, const FMurimCameraInput& Input, double EffSens,
                                                  double SmoothScale)
{
	const double NormZ = ComputeNormalizedZoom(Pose.ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	const double Boost = Input.bShiftHeld ? CameraConfig.ShiftBoostMultiplier : 1.0;
	const double PanSpeed =
	    (CameraConfig.PanBaseSpeedCmPerSec + CameraConfig.PanZoomSpeedRangeCmPerSec * NormZ) * EffSens * Boost;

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
	const double TargetVelX = (FwdX * InFwd - FwdY * InRight) * PanSpeed;
	const double TargetVelY = (FwdY * InFwd + FwdX * InRight) * PanSpeed;

	const bool bHasPanInput = (InLenSq > 1e-10);
	const double PanTau = (bHasPanInput ? CameraConfig.PanAccelTauSec : CameraConfig.PanDecelTauSec) * SmoothScale;
	const double PanAlpha = MurimCoreMath::RationalDampAlpha(FrameDt, PanTau);
	PanVelXCmPerSec += (TargetVelX - PanVelXCmPerSec) * PanAlpha;
	PanVelYCmPerSec += (TargetVelY - PanVelYCmPerSec) * PanAlpha;
	if (!bHasPanInput && (PanVelXCmPerSec * PanVelXCmPerSec + PanVelYCmPerSec * PanVelYCmPerSec) < 1e-4)
	{
		PanVelXCmPerSec = 0.0;
		PanVelYCmPerSec = 0.0;
	}

	const FMurimVec2 DragStep = ComputeDragStepAndMomentum(FrameDt, Input, EffSens, SmoothScale);
	const double DeltaX = PanVelXCmPerSec * FrameDt + DragStep.X;
	const double DeltaY = PanVelYCmPerSec * FrameDt + DragStep.Y;

	Pose.FocusXCm = ApplySoftAxisClamp(Pose.FocusXCm, DeltaX, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm);
	Pose.FocusYCm = ApplySoftAxisClamp(Pose.FocusYCm, DeltaY, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm);
}

double FMurimCameraModel::ApplySoftAxisClamp(double CurrentPos, double ProposedDelta, double MinBound,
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
	Pose.NormalizedZoom = ComputeNormalizedZoom(Pose.ArmLengthCm, CameraConfig.MinZoomCm, CameraConfig.MaxZoomCm);
	Pose.BasePitchDeg = ComputeBasePitchDeg(Pose.NormalizedZoom);
	Pose.PitchOffsetDeg = MurimCoreMath::Clamp(Pose.PitchOffsetDeg, CameraConfig.HardPitchMinDeg - Pose.BasePitchDeg,
	                                           CameraConfig.HardPitchMaxDeg - Pose.BasePitchDeg);
	Pose.EffectivePitchDeg = Pose.BasePitchDeg + Pose.PitchOffsetDeg;
}
