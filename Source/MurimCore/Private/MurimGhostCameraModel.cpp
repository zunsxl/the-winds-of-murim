#include "MurimGhostCameraModel.h"
#include "Math/UnrealMathUtility.h"
#include "MurimConfigValidator.h"
#include "MurimCoreMath.h"

FMurimGhostCameraModel::FMurimGhostCameraModel(const FMurimGhostCameraConfig& InCamConfig,
                                               const FMurimShuangjinBoundsConfig& InBoundsConfig)
{
	Configure(InCamConfig, InBoundsConfig);
}

void FMurimGhostCameraModel::Configure(const FMurimGhostCameraConfig& InCamConfig,
                                       const FMurimShuangjinBoundsConfig& InBoundsConfig)
{
	CamConfig = InCamConfig;
	BoundsConfig = InBoundsConfig;
	MurimConfigValidator::ValidateGhostCameraConfig(CamConfig);
	MurimConfigValidator::ValidateShuangjinBounds(BoundsConfig);
	SnapToHome(CamConfig.DefaultBaseFlightSpeedCmPerSec);
}

void FMurimGhostCameraModel::SnapToHome(double SavedBaseFlightSpeedCmPerSec)
{
	Pose.PositionCm = ClampToWorldBounds(CamConfig.HomePosCm);
	Pose.YawDeg = MurimCoreMath::WrapAngle360(CamConfig.HomeYawDeg);
	Pose.PitchDeg = MurimCoreMath::Clamp(CamConfig.HomePitchDeg, CamConfig.MinPitchDeg, CamConfig.MaxPitchDeg);
	Pose.ActiveSessionSpeedCmPerSec = MurimCoreMath::Clamp(
	    SavedBaseFlightSpeedCmPerSec, CamConfig.MinUserBaseSpeedCmPerSec, CamConfig.MaxUserBaseSpeedCmPerSec);
	Pose.bInHomeTransition = false;
	VelocityCmPerSec = FMurimVec3{0.0, 0.0, 0.0};
	TransitionElapsedSec = 0.0;
}

void FMurimGhostCameraModel::ResetMotion()
{
	VelocityCmPerSec = FMurimVec3{0.0, 0.0, 0.0};
	Pose.bInHomeTransition = false;
	TransitionElapsedSec = 0.0;
}

void FMurimGhostCameraModel::RequestHomeTransition()
{
	VelocityCmPerSec = FMurimVec3{0.0, 0.0, 0.0};
	TransitionStartPosCm = Pose.PositionCm;
	TransitionStartYawDeg = Pose.YawDeg;
	TransitionStartPitchDeg = Pose.PitchDeg;
	TransitionElapsedSec = 0.0;
	Pose.bInHomeTransition = true;
}

void FMurimGhostCameraModel::SetActiveSessionSpeed(double SpeedCmPerSec)
{
	Pose.ActiveSessionSpeedCmPerSec = MurimCoreMath::Clamp(
	    SpeedCmPerSec, CamConfig.MinSessionSpeedCmPerSec, CamConfig.MaxSessionSpeedCmPerSec);
}

void FMurimGhostCameraModel::SetPoseForTest(const FMurimVec3& PosCm, double YawDeg, double PitchDeg)
{
	Pose.PositionCm = ClampToWorldBounds(PosCm);
	Pose.YawDeg = MurimCoreMath::WrapAngle360(YawDeg);
	Pose.PitchDeg = MurimCoreMath::Clamp(PitchDeg, CamConfig.MinPitchDeg, CamConfig.MaxPitchDeg);
	Pose.bInHomeTransition = false;
	VelocityCmPerSec = FMurimVec3{0.0, 0.0, 0.0};
}

bool FMurimGhostCameraModel::HasManualInput(const FMurimGhostCameraInput& Input)
{
	return Input.ForwardAxis != 0 || Input.RightAxis != 0 || Input.UpAxis != 0 ||
	       FMath::Abs(Input.MouseDeltaXCounts) > 1e-9 || FMath::Abs(Input.MouseDeltaYCounts) > 1e-9;
}

double FMurimGhostCameraModel::ApplySoftAxisClamp(double CurrentPos, double ProposedDelta, double MinBound,
                                                  double MaxBound, double SoftMargin)
{
	double TaperedDelta = ProposedDelta;
	if (SoftMargin > 0.0)
	{
		if (TaperedDelta < 0.0 && CurrentPos < MinBound + SoftMargin)
		{
			const double T = MurimCoreMath::Clamp((CurrentPos - MinBound) / SoftMargin, 0.0, 1.0);
			TaperedDelta *= T;
		}
		else if (TaperedDelta > 0.0 && CurrentPos > MaxBound - SoftMargin)
		{
			const double T = MurimCoreMath::Clamp((MaxBound - CurrentPos) / SoftMargin, 0.0, 1.0);
			TaperedDelta *= T;
		}
	}
	return MurimCoreMath::Clamp(CurrentPos + TaperedDelta, MinBound, MaxBound);
}

FMurimVec3 FMurimGhostCameraModel::ClampToWorldBounds(const FMurimVec3& Pos) const
{
	return FMurimVec3{
	    MurimCoreMath::Clamp(Pos.X, BoundsConfig.PlayableMinXCm, BoundsConfig.PlayableMaxXCm),
	    MurimCoreMath::Clamp(Pos.Y, BoundsConfig.PlayableMinYCm, BoundsConfig.PlayableMaxYCm),
	    MurimCoreMath::Clamp(Pos.Z, BoundsConfig.MinWaterClearanceCm, BoundsConfig.SkyCeilingZCm),
	};
}

void FMurimGhostCameraModel::ApplyWheelSpeedSteps(double WheelSteps)
{
	if (!MurimCoreMath::IsFiniteDouble(WheelSteps) || FMath::Abs(WheelSteps) <= 1e-6)
	{
		return;
	}
	double Rem = MurimCoreMath::Clamp(WheelSteps, -1024.0, 1024.0);
	const double Factor = CamConfig.WheelStepFactor;
	while (Rem >= 1.0 && Pose.ActiveSessionSpeedCmPerSec < CamConfig.MaxSessionSpeedCmPerSec)
	{
		Pose.ActiveSessionSpeedCmPerSec *= Factor;
		Rem -= 1.0;
	}
	while (Rem <= -1.0 && Pose.ActiveSessionSpeedCmPerSec > CamConfig.MinSessionSpeedCmPerSec)
	{
		Pose.ActiveSessionSpeedCmPerSec /= Factor;
		Rem += 1.0;
	}
	if (Rem > 1e-6 && Pose.ActiveSessionSpeedCmPerSec < CamConfig.MaxSessionSpeedCmPerSec)
	{
		Pose.ActiveSessionSpeedCmPerSec *= MurimCoreMath::Lerp(1.0, Factor, Rem);
	}
	else if (Rem < -1e-6 && Pose.ActiveSessionSpeedCmPerSec > CamConfig.MinSessionSpeedCmPerSec)
	{
		Pose.ActiveSessionSpeedCmPerSec /= MurimCoreMath::Lerp(1.0, Factor, -Rem);
	}
	Pose.ActiveSessionSpeedCmPerSec = MurimCoreMath::Clamp(
	    Pose.ActiveSessionSpeedCmPerSec, CamConfig.MinSessionSpeedCmPerSec, CamConfig.MaxSessionSpeedCmPerSec);
}

FMurimVec3 FMurimGhostCameraModel::StepHomeTransition(double FrameDt)
{
	const double Dur = CamConfig.HomeTransitionDurationSec > 1e-4 ? CamConfig.HomeTransitionDurationSec : 0.85;
	TransitionElapsedSec += FrameDt;
	const double RawT = MurimCoreMath::Clamp(TransitionElapsedSec / Dur, 0.0, 1.0);
	const double Alpha = MurimCoreMath::Smootherstep01(RawT);

	const FMurimVec3 TargetPos = ClampToWorldBounds(CamConfig.HomePosCm);
	Pose.PositionCm.X = MurimCoreMath::Lerp(TransitionStartPosCm.X, TargetPos.X, Alpha);
	Pose.PositionCm.Y = MurimCoreMath::Lerp(TransitionStartPosCm.Y, TargetPos.Y, Alpha);
	Pose.PositionCm.Z = MurimCoreMath::Lerp(TransitionStartPosCm.Z, TargetPos.Z, Alpha);

	const double YawDelta = MurimCoreMath::ShortestAngleDeltaDeg(TransitionStartYawDeg, CamConfig.HomeYawDeg);
	Pose.YawDeg = MurimCoreMath::WrapAngle360(TransitionStartYawDeg + YawDelta * Alpha);
	Pose.PitchDeg = MurimCoreMath::Clamp(
	    MurimCoreMath::Lerp(TransitionStartPitchDeg, CamConfig.HomePitchDeg, Alpha),
	    CamConfig.MinPitchDeg, CamConfig.MaxPitchDeg);

	if (RawT >= 1.0)
	{
		Pose.bInHomeTransition = false;
		TransitionElapsedSec = 0.0;
	}
	return Pose.PositionCm;
}

void FMurimGhostCameraModel::UpdateLookAngles(const FMurimGhostCameraInput& Input)
{
	const double EffSens =
	    MurimCoreMath::Clamp(Input.MouseSensitivity, CamConfig.MinSensitivity, CamConfig.MaxSensitivity);
	const double DeltaX = MurimCoreMath::IsFiniteDouble(Input.MouseDeltaXCounts) ? Input.MouseDeltaXCounts : 0.0;
	const double DeltaY = MurimCoreMath::IsFiniteDouble(Input.MouseDeltaYCounts) ? Input.MouseDeltaYCounts : 0.0;
	Pose.YawDeg = MurimCoreMath::WrapAngle360(Pose.YawDeg + DeltaX * CamConfig.MouseDegPerCount * EffSens);
	const double YSign = Input.bInvertLookY ? 1.0 : -1.0;
	Pose.PitchDeg = MurimCoreMath::Clamp(
	    Pose.PitchDeg + YSign * DeltaY * CamConfig.MouseDegPerCount * EffSens,
	    CamConfig.MinPitchDeg, CamConfig.MaxPitchDeg);
}

FMurimVec3 FMurimGhostCameraModel::IntegrateTranslation(double FrameDt, const FMurimGhostCameraInput& Input)
{
	const double Fwd = static_cast<double>(FMath::Clamp(Input.ForwardAxis, -1, 1));
	const double Right = static_cast<double>(FMath::Clamp(Input.RightAxis, -1, 1));
	const double Up = static_cast<double>(FMath::Clamp(Input.UpAxis, -1, 1));

	const double CosYaw = MurimCoreMath::LutCosDeg(Pose.YawDeg);
	const double SinYaw = MurimCoreMath::LutSinDeg(Pose.YawDeg);
	const double RawX = Fwd * CosYaw - Right * SinYaw;
	const double RawY = Fwd * SinYaw + Right * CosYaw;
	const double RawZ = Up;

	double SpeedMult = 1.0;
	if (Input.bShiftHeld && !Input.bAltHeld)
	{
		SpeedMult = CamConfig.ShiftMultiplier;
	}
	else if (Input.bAltHeld && !Input.bShiftHeld)
	{
		SpeedMult = CamConfig.AltMultiplier;
	}

	FMurimVec3 TargetVel{0.0, 0.0, 0.0};
	const double LenSq = RawX * RawX + RawY * RawY + RawZ * RawZ;
	const bool bHasMoveInput = LenSq > 1e-12;
	if (bHasMoveInput)
	{
		const double InvLen = 1.0 / FMath::Sqrt(LenSq);
		const double Speed = Pose.ActiveSessionSpeedCmPerSec * SpeedMult;
		TargetVel.X = RawX * InvLen * Speed;
		TargetVel.Y = RawY * InvLen * Speed;
		TargetVel.Z = RawZ * InvLen * Speed;
	}

	const double DampAlpha =
	    MurimCoreMath::RationalDampAlpha(FrameDt, bHasMoveInput ? CamConfig.AccelTauSec : CamConfig.DecelTauSec);
	VelocityCmPerSec.X = MurimCoreMath::Lerp(VelocityCmPerSec.X, TargetVel.X, DampAlpha);
	VelocityCmPerSec.Y = MurimCoreMath::Lerp(VelocityCmPerSec.Y, TargetVel.Y, DampAlpha);
	VelocityCmPerSec.Z = MurimCoreMath::Lerp(VelocityCmPerSec.Z, TargetVel.Z, DampAlpha);

	if (!bHasMoveInput && FMath::Abs(VelocityCmPerSec.X) < 0.01 && FMath::Abs(VelocityCmPerSec.Y) < 0.01 &&
	    FMath::Abs(VelocityCmPerSec.Z) < 0.01)
	{
		VelocityCmPerSec = FMurimVec3{0.0, 0.0, 0.0};
	}

	const double VertSoftMargin =
	    BoundsConfig.SoftClampMarginCm < 120.0 ? BoundsConfig.SoftClampMarginCm : 120.0;
	return FMurimVec3{
	    ApplySoftAxisClamp(Pose.PositionCm.X, VelocityCmPerSec.X * FrameDt, BoundsConfig.PlayableMinXCm,
	                       BoundsConfig.PlayableMaxXCm, BoundsConfig.SoftClampMarginCm),
	    ApplySoftAxisClamp(Pose.PositionCm.Y, VelocityCmPerSec.Y * FrameDt, BoundsConfig.PlayableMinYCm,
	                       BoundsConfig.PlayableMaxYCm, BoundsConfig.SoftClampMarginCm),
	    ApplySoftAxisClamp(Pose.PositionCm.Z, VelocityCmPerSec.Z * FrameDt, BoundsConfig.MinWaterClearanceCm,
	                       BoundsConfig.SkyCeilingZCm, VertSoftMargin),
	};
}

FMurimVec3 FMurimGhostCameraModel::Step(double DeltaSeconds, const FMurimGhostCameraInput& Input)
{
	if (Input.bPaused)
	{
		ResetMotion();
		return Pose.PositionCm;
	}

	const double FrameDt = MurimCoreMath::Clamp(DeltaSeconds, 0.0, CamConfig.MaxFrameDtSec);
	ApplyWheelSpeedSteps(Input.WheelSteps);

	if (Pose.bInHomeTransition && HasManualInput(Input))
	{
		Pose.bInHomeTransition = false;
		TransitionElapsedSec = 0.0;
	}
	if (Pose.bInHomeTransition)
	{
		return StepHomeTransition(FrameDt);
	}

	UpdateLookAngles(Input);
	return IntegrateTranslation(FrameDt, Input);
}

void FMurimGhostCameraModel::CommitResolvedPosition(const FMurimVec3& WorldResolvedPosCm)
{
	Pose.PositionCm = ClampToWorldBounds(WorldResolvedPosCm);
}

void FMurimGhostCameraModel::CommitResolvedPose(const FMurimVec3& WorldResolvedPosCm, double YawDeg, double PitchDeg,
                                                bool bStillInHomeTransition)
{
	Pose.PositionCm = ClampToWorldBounds(WorldResolvedPosCm);
	Pose.YawDeg = MurimCoreMath::WrapAngle360(YawDeg);
	Pose.PitchDeg = MurimCoreMath::Clamp(PitchDeg, CamConfig.MinPitchDeg, CamConfig.MaxPitchDeg);
	Pose.bInHomeTransition = bStillInHomeTransition;
	if (!bStillInHomeTransition)
	{
		TransitionElapsedSec = 0.0;
	}
}

void FMurimGhostCameraModel::EvaluateTitleDrift(double ElapsedTitleSec, FMurimVec3& OutPosCm, double& OutYawDeg,
                                                double& OutPitchDeg) const
{
	const double Period = CamConfig.TitleDriftPeriodSec > 1.0 ? CamConfig.TitleDriftPeriodSec : 48.0;
	const double Turns = ElapsedTitleSec / Period;
	const double PingPong01 = 0.5 * (1.0 - MurimCoreMath::LutCosNormalized(Turns));

	OutPosCm.X = MurimCoreMath::Lerp(CamConfig.TitleDriftStartPosCm.X, CamConfig.TitleDriftEndPosCm.X, PingPong01);
	OutPosCm.Y = MurimCoreMath::Lerp(CamConfig.TitleDriftStartPosCm.Y, CamConfig.TitleDriftEndPosCm.Y, PingPong01);
	OutPosCm.Z = MurimCoreMath::Lerp(CamConfig.TitleDriftStartPosCm.Z, CamConfig.TitleDriftEndPosCm.Z, PingPong01);

	const FMurimVec3 LookDir{
	    CamConfig.TitleDriftLookTargetCm.X - OutPosCm.X,
	    CamConfig.TitleDriftLookTargetCm.Y - OutPosCm.Y,
	    CamConfig.TitleDriftLookTargetCm.Z - OutPosCm.Z,
	};
	MurimCoreMath::DirectionToYawPitchDeg(LookDir, OutYawDeg, OutPitchDeg);
}
