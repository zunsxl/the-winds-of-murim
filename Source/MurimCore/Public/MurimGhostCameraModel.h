#pragma once

#include "MurimCoreTypes.h"

/** Per-frame input state fed from MurimGame PlayerController into FMurimGhostCameraModel. */
struct MURIMCORE_API FMurimGhostCameraInput
{
	int32 ForwardAxis = 0; // +1 W, -1 S
	int32 RightAxis = 0;   // +1 D, -1 A
	int32 UpAxis = 0;      // +1 Space, -1 C
	bool bShiftHeld = false;
	bool bAltHeld = false;
	double MouseDeltaXCounts = 0.0;
	double MouseDeltaYCounts = 0.0;
	double WheelSteps = 0.0;
	double MouseSensitivity = 1.0;
	bool bInvertLookY = false;
	double SavedBaseFlightSpeedCmPerSec = 600.0;
	bool bPaused = false;
};

/** Pose snapshot of the bounded 6-DOF ghost inspection camera. */
struct MURIMCORE_API FMurimGhostCameraPose
{
	FMurimVec3 PositionCm{-17200.0, -1800.0, 390.0};
	double YawDeg = 12.0;
	double PitchDeg = -4.0;
	double ActiveSessionSpeedCmPerSec = 600.0;
	bool bInHomeTransition = false;
};

/**
 * Pure deterministic 6-DOF ghost inspection camera kinematics (v0.2.0 DEC-097, F-03).
 * Zero Engine/UObject/transcendental dependencies.
 */
class MURIMCORE_API FMurimGhostCameraModel
{
public:
	explicit FMurimGhostCameraModel(const FMurimGhostCameraConfig& InCamConfig = FMurimGhostCameraConfig{},
	                                const FMurimShuangjinBoundsConfig& InBoundsConfig = FMurimShuangjinBoundsConfig{});

	void Configure(const FMurimGhostCameraConfig& InCamConfig, const FMurimShuangjinBoundsConfig& InBoundsConfig);
	void SnapToHome(double SavedBaseFlightSpeedCmPerSec = 600.0);
	void ResetMotion();
	void RequestHomeTransition();
	void SetActiveSessionSpeed(double SpeedCmPerSec);
	void SetPoseForTest(const FMurimVec3& PosCm, double YawDeg, double PitchDeg);

	/** Advances look, wheel speed stepping, Home transition, and desired translation. */
	FMurimVec3 Step(double DeltaSeconds, const FMurimGhostCameraInput& Input);

	/** Commits world-resolved position after UE5 sweep-and-slide collision, clamping silently to bounds. */
	void CommitResolvedPosition(const FMurimVec3& WorldResolvedPosCm);

	/** Commits world-resolved pose during arclength-routed Home transitions without resetting speed. */
	void CommitResolvedPose(const FMurimVec3& WorldResolvedPosCm, double YawDeg, double PitchDeg,
	                        bool bStillInHomeTransition);

	/** Deterministic Title Screen waterfront drift over Shuangjin Twin-Ford harbor. */
	void EvaluateTitleDrift(double ElapsedTitleSec, FMurimVec3& OutPosCm, double& OutYawDeg,
	                        double& OutPitchDeg) const;

	const FMurimGhostCameraPose& GetPose() const { return Pose; }
	const FMurimVec3& GetVelocityCmPerSec() const { return VelocityCmPerSec; }
	const FMurimGhostCameraConfig& GetCameraConfig() const { return CamConfig; }
	const FMurimShuangjinBoundsConfig& GetBoundsConfig() const { return BoundsConfig; }

private:
	static bool HasManualInput(const FMurimGhostCameraInput& Input);
	static double ApplySoftAxisClamp(double CurrentPos, double ProposedDelta, double MinBound, double MaxBound,
	                                 double SoftMargin);
	FMurimVec3 ClampToWorldBounds(const FMurimVec3& Pos) const;
	void ApplyWheelSpeedSteps(double WheelSteps);
	FMurimVec3 StepHomeTransition(double FrameDt);
	void UpdateLookAngles(const FMurimGhostCameraInput& Input);
	FMurimVec3 IntegrateTranslation(double FrameDt, const FMurimGhostCameraInput& Input);

	FMurimGhostCameraConfig CamConfig;
	FMurimShuangjinBoundsConfig BoundsConfig;
	FMurimGhostCameraPose Pose;
	FMurimVec3 VelocityCmPerSec{0.0, 0.0, 0.0};

	// Home transition state
	FMurimVec3 TransitionStartPosCm{0.0, 0.0, 0.0};
	double TransitionStartYawDeg = 0.0;
	double TransitionStartPitchDeg = 0.0;
	double TransitionElapsedSec = 0.0;
};
