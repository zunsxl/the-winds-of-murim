#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "InputActionValue.h"
#include "MurimCameraModel.h"
#include "MurimPlayerController.generated.h"

class AMurimCameraRig;
class FViewport;
class UInputAction;
class UInputMappingContext;

DECLARE_MULTICAST_DELEGATE_OneParam(FOnMurimCameraDragStateChanged, bool);

/**
 * PlayerController managing programmatic Enhanced Input (IMC_LiveValley / IMC_ModalUI),
 * RMB ground drag, MMB rotate/tilt, screen-edge panning, and OS focus-loss cleanup.
 */
UCLASS()
class MURIMGAME_API AMurimPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	AMurimPlayerController();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void SetupInputComponent() override;
	virtual void PlayerTick(float DeltaTime) override;

	void SetCameraRig(AMurimCameraRig* InRig);
	void SetInputModeState(EMurimGameSessionState NewState);
	void SetPointerOverHud(bool bInOverHud);
	void ClearHeldInputs();

	/** Exposed for deterministic T-ENG-03/04/10/18 tests & playtest harness. */
	void SimulateApplicationFocusChanged(bool bIsFocused);
	void InjectSyntheticKeyAxis(int32 Forward, int32 Right, int32 Yaw, int32 Pitch, bool bShift);
	void InjectSyntheticMouseDrag(bool bRmb, bool bMmb, const FVector2D& DeltaPx, bool bAlt = false);
	void InjectSyntheticWheelNotches(float Notches, bool bCtrl = false, const FVector2D* CursorScreenPx = nullptr);
	void InjectSyntheticKeyboardZoom(float Axis, bool bShift = false);
	void TriggerDoubleClickGroundAtScreenPos(const FVector2D& ScreenPx);
	void TriggerDoubleClickTiltReset();
	void TriggerYawStep45(int32 Direction);
	void TriggerNorthReset();
	void TriggerTiltReset();
	void SaveBookmark(int32 SlotIndex);
	void RecallBookmark(int32 SlotIndex);
	void SeedDefaultBookmarks(const FMurimCameraBookmark (&InBookmarks)[4]);
	const FMurimCameraBookmark& GetBookmark(int32 SlotIndex) const;

	bool IsCameraDragActive() const
	{
		return bCameraDragActive;
	}
	bool IsPointerOverHud() const
	{
		return bPointerOverHud;
	}
	bool IsWindowFocused() const
	{
		return bWindowFocused;
	}
	bool IsLiveValleyInputEnabled() const
	{
		return SessionState == EMurimGameSessionState::LiveValley;
	}
	bool IsEdgePanAllowed() const;

	UInputMappingContext* GetLiveValleyMappingContext() const
	{
		return LiveValleyMappingContext;
	}
	UInputMappingContext* GetModalUiMappingContext() const
	{
		return ModalUiMappingContext;
	}
	const TArray<TObjectPtr<UInputAction>>& GetRegisteredActions() const
	{
		return RegisteredActions;
	}

	FOnMurimCameraDragStateChanged& OnCameraDragStateChanged()
	{
		return CameraDragStateChangedDelegate;
	}

private:
	void CreateProgrammaticInputAssets();
	void BuildLiveValleyMappings();
	void BuildModalUiMappings();
	void BindEnhancedInputActions();
	void RefreshInputMappingPriority();

	void OnActionPan(const FInputActionValue& Value);
	void OnActionShift(const FInputActionValue& Value);
	void OnActionDragPan(const FInputActionValue& Value);
	void OnActionYaw(const FInputActionValue& Value);
	void OnActionDragRotateTilt(const FInputActionValue& Value);
	void OnActionPitch(const FInputActionValue& Value);
	void OnActionZoom(const FInputActionValue& Value);
	void OnActionKeyboardZoom(const FInputActionValue& Value);
	void OnActionAltOrbitZoom(const FInputActionValue& Value);
	void OnActionResetTilt();
	void OnActionYawStepLeft();
	void OnActionYawStepRight();
	void OnActionFaceNorth();
	void OnDoubleClickLmb();
	void OnDoubleClickMmb();
	void OnActionBookmark1();
	void OnActionBookmark2();
	void OnActionBookmark3();
	void OnActionBookmark4();
	void HandleBookmarkInput(int32 SlotIndex);
	void OnActionResetHome();
	void OnActionClockPause();
	void OnActionClockSpeed1();
	void OnActionClockSpeed2();
	void OnActionClockSpeed3();
	void ApplyClockSpeedInput(EMurimClockSpeed Speed);
	void OnActionToggleHud();
	void OnActionSystemMenu();

	void ComputeEdgePanInput(double& OutEdgeX, double& OutEdgeY) const;
	void ComputeRmbGroundDelta(double& OutDeltaXCm, double& OutDeltaYCm);
	void ComputeMmbDragDelta(double& OutDeltaXPx, double& OutDeltaYPx);
	void PopulateCursorGroundHit(const AMurimCameraRig& Rig, FMurimCameraInput& OutInput) const;
	void GatherDragAndCursorInputs(const AMurimCameraRig& Rig, FMurimCameraInput& OutInput);
	void LatchRmbDragAnchor(const AMurimCameraRig& Rig, const FVector2D& ScreenPx);
	void UpdateCameraDragCursorState();
	void HandleApplicationActivationChanged(bool bIsFocused);
	void HandleViewportResized(FViewport* InViewport, uint32 ResizeFlags);

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> LiveValleyMappingContext = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> ModalUiMappingContext = nullptr;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInputAction>> RegisteredActions;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraPan = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraShiftBoost = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraDragPan = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraYaw = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraDragRotateTilt = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraPitch = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraZoom = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraKeyboardZoom = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraAltOrbitZoom = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraResetTilt = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraYawStepLeft = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraYawStepRight = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraFaceNorth = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraBookmark1 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraBookmark2 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraBookmark3 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraBookmark4 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraResetHome = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaClockPause = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaClockSpeed1 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaClockSpeed2 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaClockSpeed3 = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaToggleHud = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaSystemMenu = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaModalConsume = nullptr;

	TWeakObjectPtr<AMurimCameraRig> CachedCameraRig;
	FMurimCameraConfig CachedCameraConfig;
	EMurimGameSessionState SessionState = EMurimGameSessionState::TitleScreen;
	FMurimCameraBookmark Bookmarks[4];

	int32 HeldForwardAxis = 0;
	int32 HeldRightAxis = 0;
	int32 HeldYawAxis = 0;
	int32 HeldPitchAxis = 0;
	double HeldKeyboardZoomAxis = 0.0;
	bool bShiftHeld = false;
	bool bRmbHeld = false;
	bool bMmbHeld = false;
	bool bAltLmbHeld = false;
	bool bAltRmbHeld = false;
	bool bHasDragAnchorPlane = false;
	double DragAnchorPlaneZCm = 0.0;
	bool bHasPrevDragCursor = false;
	FVector2D PrevDragCursorPx = FVector2D::ZeroVector;
	FVector2D SyntheticDragDeltaPx = FVector2D::ZeroVector;
	double PendingWheelNotches = 0.0;
	double PendingCtrlWheelPitchNotches = 0.0;
	bool bHasSyntheticWheelCursor = false;
	FVector2D SyntheticWheelCursorPx = FVector2D::ZeroVector;

	bool bPointerOverHud = false;
	bool bWindowFocused = true;
	bool bCameraDragActive = false;
	bool bInputAssetsCreated = false;

	FOnMurimCameraDragStateChanged CameraDragStateChangedDelegate;
};
