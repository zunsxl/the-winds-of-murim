#pragma once

#include "MurimCoreTypes.h"

/** Per-frame input state fed from MurimGame PlayerController into FMurimCameraModel. */
struct MURIMCORE_API FMurimCameraInput
{
	int32 ForwardAxis = 0; // (+W) + (-S) in {-1, 0, +1}
	int32 RightAxis = 0;   // (+D) + (-A) in {-1, 0, +1}
	int32 YawAxis = 0;     // (+E) + (-Q) in {-1, 0, +1}
	int32 PitchAxis = 0;   // (+R) + (-F) in {-1, 0, +1}
	bool bShiftHeld = false;
	double EdgePanX = 0.0;             // Screen-right normalized [-1, 1]
	double EdgePanY = 0.0;             // Screen-up normalized [-1, 1]
	double RmbGroundHitDeltaXCm = 0.0; // Ground-plane intersection delta X
	double RmbGroundHitDeltaYCm = 0.0; // Ground-plane intersection delta Y
	double MmbDeltaXPx = 0.0;          // Horizontal MMB drag pixels
	double MmbDeltaYPx = 0.0;          // Vertical MMB drag pixels
	double WheelDeltaNotches = 0.0;    // +Up (zoom in), -Down (zoom out)
	double Sensitivity = 1.0;          // User camera sensitivity [0.25, 2.50]
	bool bHasTerrainHit = false;
	double TargetTerrainZCm = 0.0;
};

/** Resulting deterministic camera pose evaluated by AMurimCameraRig. */
struct MURIMCORE_API FMurimCameraPose
{
	double FocusXCm = -15000.0;
	double FocusYCm = 0.0;
	double FocusZCm = 0.0;
	double YawDeg = 0.0;
	double ArmLengthCm = 9500.0;
	double TargetArmLengthCm = 9500.0;
	double BasePitchDeg = -43.0;
	double PitchOffsetDeg = 0.0;
	double EffectivePitchDeg = -43.0;
	double NormalizedZoom = 0.5422535;
	bool bAutoTransitionActive = false;
};

/**
 * Pure deterministic Manor Lords-style angled top-down camera model.
 * Zero UObject/Engine/transcendental dependencies; updates independently of clock pause.
 */
class MURIMCORE_API FMurimCameraModel
{
public:
	explicit FMurimCameraModel(const FMurimCameraConfig& InCameraConfig = FMurimCameraConfig{},
	                           const FMurimValleyBoundsConfig& InBoundsConfig = FMurimValleyBoundsConfig{});

	void Configure(const FMurimCameraConfig& InCameraConfig, const FMurimValleyBoundsConfig& InBoundsConfig);
	void SnapToHome(double InitialTerrainZCm = 0.0);
	void RequestHomeTransition();
	void RequestNorthReset();

	void Step(double DeltaSeconds, const FMurimCameraInput& Input);

	/** Evaluates deterministic Title Screen elliptical orbit at ElapsedTitleSec. */
	FMurimCameraPose EvaluateTitleOrbit(double ElapsedTitleSec, double TerrainZCm = 0.0) const;

	const FMurimCameraConfig& GetCameraConfig() const
	{
		return CameraConfig;
	}
	const FMurimValleyBoundsConfig& GetBoundsConfig() const
	{
		return BoundsConfig;
	}
	const FMurimCameraPose& GetPose() const
	{
		return Pose;
	}

	bool IsAutoTransitionActive() const
	{
		return bAutoTransitionActive;
	}
	double ComputeBasePitchDeg(double NormalizedZoom) const;

private:
	enum class ETransitionKind : uint8
	{
		None = 0,
		Home = 1,
		North = 2
	};

	bool HasDirectControlInput(const FMurimCameraInput& Input) const;
	void BeginAutoTransition(ETransitionKind Kind, double DurationSec, double TargetYawDeg);
	void StepAutoTransition(double FrameDt);
	void ApplyManualControls(double FrameDt, const FMurimCameraInput& Input);
	void ApplyWheelAndPitch(double FrameDt, const FMurimCameraInput& Input, double EffSens);
	void ApplyPanAndPerimeterClamp(double FrameDt, const FMurimCameraInput& Input, double EffSens);
	double ApplySoftAxisClamp(double CurrentPos, double ProposedDelta, double MinBound, double MaxBound) const;
	void RefreshDerivedPitch();

	FMurimCameraConfig CameraConfig;
	FMurimValleyBoundsConfig BoundsConfig;
	FMurimCameraPose Pose;

	bool bAutoTransitionActive = false;
	ETransitionKind TransitionKind = ETransitionKind::None;
	double TransitionElapsedSec = 0.0;
	double TransitionDurationSec = 0.65;
	double TransitionStartFocusX = 0.0;
	double TransitionStartFocusY = 0.0;
	double TransitionStartYawDeg = 0.0;
	double TransitionYawDeltaDeg = 0.0;
	double TransitionStartArmLength = 9500.0;
	double TransitionStartPitchOffset = 0.0;
};
