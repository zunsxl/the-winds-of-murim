#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "InputActionValue.h"
#include "MurimPlayerController.generated.h"

class AMurimGhostCamera;
class AMurimHeroCharacter;
class FViewport;
class UInputAction;
class UInputMappingContext;

/**
 * PlayerController managing programmatic Enhanced Input (IMC_LiveCity / IMC_ModalUI),
 * 6-DOF ghost inspection movement (WASD + Space/C + Mouse2D + Wheel speed + Shift/Alt),
 * contextual [E] working door interaction, [T] Pass Time modal, [Home], [F10], [Esc],
 * and non-stacking OS focus-loss cleanup.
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

	void SetGhostCamera(AMurimGhostCamera* InGhostCamera);
	AMurimGhostCamera* GetGhostCamera() const { return CachedGhostCamera.Get(); }
	/** Hands the view, the body and the hero keys to this hero, or back to the free camera with nullptr. */
	void SetControlledHero(AMurimHeroCharacter* InHero);
	AMurimHeroCharacter* GetControlledHero() const { return ControlledHero.Get(); }
	void SetInputModeState(EMurimGameSessionState NewState);
	void ClearHeldInputs();

	/** Exposed for deterministic T-ENG-03/04/10 tests & playtest harness. */
	void SimulateApplicationFocusChanged(bool bIsFocused);
	/** True when an OS focus-loss event should be ignored (rendering offscreen). */
	static bool ShouldIgnoreOsApplicationActivationChange(bool bIsFocused, bool bRenderingOffScreen);
#if !UE_BUILD_SHIPPING
	/** Test helper verifying offscreen OS focus isolation without mutating global Slate state. */
	void SimulateOsApplicationFocusChangedForTest(bool bIsFocused, bool bRenderingOffScreen);
#endif
	void InjectSyntheticKeyAxis(int32 Forward, int32 Right, int32 Up, bool bShift = false, bool bAlt = false);
	void InjectSyntheticMouseLook(const FVector2D& RawCounts);
	void InjectSyntheticWheelSteps(float Steps);
	void InjectHeroMove(int32 Forward, int32 Right);
	void InjectHeroSprint(bool bHeld);
	void InjectHeroWalkKey(bool bDown);
	void InjectHeroWalkToggle();
	void InjectHeroJump();
	void InjectHeroShoulderSwap();
	bool TriggerInteractDoor();
	void TriggerReturnHome();

	bool IsWindowFocused() const { return bWindowFocused; }
	bool IsWalkToggled() const { return bWalkToggled; }
	bool IsSprintToggled() const { return bSprintToggled; }
	bool IsLiveCityInputEnabled() const { return SessionState == EMurimGameSessionState::LiveCity; }
	EMurimGameSessionState GetSessionState() const { return SessionState; }

	UInputMappingContext* GetLiveCityMappingContext() const { return LiveCityMappingContext; }
	UInputMappingContext* GetHeroMappingContext() const { return HeroMappingContext; }
	UInputMappingContext* GetModalUiMappingContext() const { return ModalUiMappingContext; }
	const TArray<TObjectPtr<UInputAction>>& GetRegisteredActions() const { return RegisteredActions; }

private:
	void CreateProgrammaticInputAssets();
	void BuildLiveCityMappings();
	void BuildHeroMappings();
	void BuildModalUiMappings();
	void BindEnhancedInputActions();
	void RefreshInputMappingPriority();
	void HandleUserSettingsChanged();

	void OnActionMovePlanar(const FInputActionValue& Value);
	void OnActionMoveVertical(const FInputActionValue& Value);
	void OnActionCameraLook(const FInputActionValue& Value);
	void OnActionShift(const FInputActionValue& Value);
	void OnActionAlt(const FInputActionValue& Value);
	void OnActionWheelSpeed(const FInputActionValue& Value);
	void OnActionWalkKeyDown();
	void OnActionWalkKeyUp();
	void OnActionJump();
	void OnActionShoulderSwap();
	void OnActionTogglePlayMode();
	void OnActionInteractDoor();
	void OnActionReturnHome();
	void OnActionPassTime();
	void OnActionToggleHud();
	void OnActionSystemMenu();

	bool IsHeroInputLive() const;
	/** Holds or toggles the sprint, as the player chose in the settings. */
	void SetShiftHeld(bool bHeld);
	bool WantsSprint(const AMurimHeroCharacter& Hero);
	void TickHero();
	void TickGhostCamera(float DeltaTime);

	void HandleOsApplicationActivationChanged(bool bIsFocused);
	void HandleApplicationActivationChanged(bool bIsFocused);
	void HandleViewportResized(FViewport* InViewport, uint32 ResizeFlags);

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> LiveCityMappingContext = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> HeroMappingContext = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputMappingContext> ModalUiMappingContext = nullptr;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInputAction>> RegisteredActions;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaMovePlanar = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaMoveVertical = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaCameraLook = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaSprintShift = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaPrecisionAlt = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaWheelSpeed = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaWalkToggle = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaJump = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaShoulderSwap = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaTogglePlayMode = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaInteractDoor = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaReturnHome = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaPassTime = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaToggleHud = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaSystemMenu = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UInputAction> IaModalConsume = nullptr;

	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	TWeakObjectPtr<AMurimHeroCharacter> ControlledHero;
	EMurimGameSessionState SessionState = EMurimGameSessionState::TitleScreen;

	int32 HeldForwardAxis = 0;
	int32 HeldRightAxis = 0;
	int32 HeldUpAxis = 0;
	bool bShiftHeld = false;
	bool bAltHeld = false;
	bool bSprintToggled = false;
	bool bHeroWasMoving = false;
	bool bWalkToggled = false; // Kept through doors, stairs, jumps and menus
	bool bWalkKeyDown = false; // Alt toggles on release, so Alt+Tab and Alt+Enter leave the walk alone
	bool bJumpPending = false;
	double PendingMouseDeltaXCounts = 0.0;
	double PendingMouseDeltaYCounts = 0.0;
	double PendingWheelSteps = 0.0;
	double LastAppliedBaseFlightSpeedCmPerSec = 600.0;

	bool bWindowFocused = true;
	bool bInputAssetsCreated = false;
	FDelegateHandle SettingsChangedHandle;
};
