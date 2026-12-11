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
	bool bRmbDragActive = false;       // True while RMB drag is held for release glide
	double MmbDeltaXPx = 0.0;          // Horizontal MMB / Alt+LMB drag pixels
	double MmbDeltaYPx = 0.0;          // Vertical MMB / Alt+LMB drag pixels
	double WheelDeltaNotches = 0.0;    // +Up (zoom in), -Down (zoom out)
	double KeyboardZoomAxis = 0.0;     // +1 (=, PgUp, Num+), -1 (-, PgDn, Num-)
	double AltRmbZoomDeltaPx = 0.0;    // Vertical Alt+RMB drag pixels
	double CtrlWheelPitchNotches = 0.0;
	bool bZoomToCursor = true;
	bool bHasCursorGroundHit = false;
	double CursorWorldXCm = 0.0;
	double CursorWorldYCm = 0.0;
	bool bAutoPitchOnZoom = true;
	bool bInvertOrbitYaw = false;
	bool bInvertPitchTilt = false;
	double Smoothing01 = 0.65;         // User camera smoothing [0.00, 1.00]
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
	double BasePitchDeg = -32.2757;
	double PitchOffsetDeg = 0.0;
	double EffectivePitchDeg = -32.2757;
	double NormalizedZoom = 0.2741935;
	bool bAutoTransitionActive = false;
};

/**
 * Pure deterministic Manor Lords-style angled top-down camera model.
 * Uses C1 rational velocity/rotation/drag damping and quintic smootherstep transitions.
 * Zero UObject/Engine/transcendental dependencies; updates independently of clock pause.
 */
class MURIMCORE_API FMurimCameraModel
{
public:
	explicit FMurimCameraModel(const FMurimCameraConfig& InCameraConfig = FMurimCameraConfig{},
	                           const FMurimValleyBoundsConfig& InBoundsConfig = FMurimValleyBoundsConfig{});

	void Configure(const FMurimCameraConfig& InCameraConfig, const FMurimValleyBoundsConfig& InBoundsConfig);
	void SnapToHome(double InitialTerrainZCm = 0.0);
	void ResetMotion();
	void RequestHomeTransition();
	void RequestNorthReset();
	void RequestYawStep45(int32 Direction);
	void RequestTiltReset();
	void RequestFocusGlide(double TargetXCm, double TargetYCm);
	void RequestBookmarkTransition(const FMurimCameraBookmark& Bookmark);

	void Step(double DeltaSeconds, const FMurimCameraInput& Input);

	/** Evaluates deterministic Title Screen elliptical orbit at ElapsedTitleSec. */
	FMurimCameraPose EvaluateTitleOrbit(double ElapsedTitleSec, double TerrainZCm = 0.0) const;

	const FMurimCameraConfig& GetCameraConfig() const { return CameraConfig; }
	const FMurimValleyBoundsConfig& GetBoundsConfig() const { return BoundsConfig; }
	const FMurimCameraPose& GetPose() const { return Pose; }
	double GetPanVelocityXCmPerSec() const { return PanVelXCmPerSec; }
	double GetPanVelocityYCmPerSec() const { return PanVelYCmPerSec; }
	double GetDragVelocityXCmPerSec() const { return DragVelXCmPerSec; }
	double GetDragVelocityYCmPerSec() const { return DragVelYCmPerSec; }
	double GetTargetPitchOffsetDeg() const { return TargetPitchOffsetDeg; }

	bool IsAutoTransitionActive() const { return bAutoTransitionActive; }
	double ComputeBasePitchDeg(double NormalizedZoom) const;

private:
	enum class ETransitionKind : uint8
	{
		None = 0,
		Home = 1,
		North = 2,
		YawStep45 = 3,
		TiltReset = 4,
		FocusGlide = 5,
		BookmarkRecall = 6
	};

	static bool TransitionAffectsFocus(ETransitionKind Kind);
	static bool TransitionAffectsYaw(ETransitionKind Kind);
	static bool TransitionAffectsZoom(ETransitionKind Kind);
	static bool TransitionAffectsPitch(ETransitionKind Kind);
	bool HasDirectControlInput(const FMurimCameraInput& Input) const;
	void BeginTransition(ETransitionKind Kind, double DurationSec, double TargetYawDeg);
	void CancelAutoTransitionWithContinuity();
	void StepAutoTransition(double FrameDt);
	void ApplyManualControls(double FrameDt, const FMurimCameraInput& Input);
	void ApplyZoomControls(double FrameDt, const FMurimCameraInput& Input, double EffSens);
	void ApplyPitchControls(double FrameDt, const FMurimCameraInput& Input, double EffSens, double RotAlpha);
	void ApplyYawControls(double FrameDt, const FMurimCameraInput& Input, double EffSens, double RotAlpha);
	FMurimVec2 ComputeDragStepAndMomentum(double FrameDt, const FMurimCameraInput& Input, double EffSens,
	                                      double SmoothScale);
	void ApplyPanAndPerimeterClamp(double FrameDt, const FMurimCameraInput& Input, double EffSens,
	                               double SmoothScale);
	double ApplySoftAxisClamp(double CurrentPos, double ProposedDelta, double MinBound, double MaxBound) const;
	void RefreshDerivedPitch();

	FMurimCameraConfig CameraConfig;
	FMurimValleyBoundsConfig BoundsConfig;
	FMurimCameraPose Pose;

	double PanVelXCmPerSec = 0.0;
	double PanVelYCmPerSec = 0.0;
	double DragVelXCmPerSec = 0.0;
	double DragVelYCmPerSec = 0.0;
	double LastDragVelXCmPerSec = 0.0;
	double LastDragVelYCmPerSec = 0.0;
	double DragStationarySec = 0.0;
	bool bPrevRmbDragActive = false;

	double TargetYawDeltaDeg = 0.0;
	double TargetPitchOffsetDeg = 0.0;

	bool bAutoTransitionActive = false;
	ETransitionKind TransitionKind = ETransitionKind::None;
	double TransitionElapsedSec = 0.0;
	double TransitionDurationSec = 0.65;
	double TransitionStartFocusX = 0.0;
	double TransitionStartFocusY = 0.0;
	double TransitionTargetFocusX = 0.0;
	double TransitionTargetFocusY = 0.0;
	double TransitionStartYawDeg = 0.0;
	double TransitionYawDeltaDeg = 0.0;
	double TransitionTargetYawDeg = 0.0;
	double TransitionStartArmLength = 9500.0;
	double TransitionTargetArmLength = 9500.0;
	double TransitionStartPitchOffset = 0.0;
	double TransitionTargetPitchOffset = 0.0;
};
