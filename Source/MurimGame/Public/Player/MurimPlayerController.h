#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Sim/MurimSimTypes.h"
#include "MurimPlayerController.generated.h"

class AMurimCameraPawn;
class IMurimPointerBlocker;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

#if PLATFORM_WINDOWS
class FMurimRawMouseMessageHandler;
#endif

DECLARE_MULTICAST_DELEGATE(FOnMurimPlayerInputEvent);

/**
 * Player controller handling Enhanced Input bindings (§3.5.7), physical-pixel edge panning,
 * unclamped Win32 raw orbit deltas, panel pointer blocking, and input gating (§3.9.3–§3.9.4).
 */
UCLASS()
class MURIMGAME_API AMurimPlayerController : public APlayerController
{
    GENERATED_BODY()

public:
    AMurimPlayerController();
    virtual ~AMurimPlayerController() override;

    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void SetupInputComponent() override;
    virtual void PlayerTick(float DeltaTime) override;

    /** Adds or removes IMC_Murim and updates input mapping active state (§3.9.1). */
    void SetInputMappingEnabled(bool bEnabled);
    bool IsInputMappingEnabled() const
    {
        return bInputMappingEnabled;
    }

    /** Configures FInputModeGameAndUI with visible system cursor and LockAlways viewport lock (§3.5.7). */
    void ApplyGameInputMode();

    /** Flushes pressed keys and clears all held camera inputs on focus loss (§3.9.4). */
    void FlushInputsForFocusLoss();

    /** Registers/unregisters HUD panels implementing IMurimPointerBlocker (§3.5.7). */
    void RegisterPointerBlocker(const IMurimPointerBlocker* Blocker);
    void UnregisterPointerBlocker(const IMurimPointerBlocker* Blocker);
    bool IsAnyPointerOverPanel() const;

    /** Direct raw-mouse delta injection for Automation tests while IA_Orbit is held (§3.5.7). */
    void InjectOrbitRawMouseDelta(const FVector2D& DeltaCounts);
    void SetOrbitHeldForTest(bool bHeld);
    bool IsOrbitHeld() const
    {
        return bOrbitHeld;
    }

#if !UE_BUILD_SHIPPING
    /** Scripted key/mouse-button, wheel-notch, and viewport cursor injectors for automated playtests (§3.4.3). */
    void InjectKeyInput(const FKey& Key, bool bPressed);
    void InjectWheelNotches(float Notches);
    void SetSimulatedCursorPosition(const FVector2D& ViewportPos);
    void ClearSimulatedCursorPosition();
    bool HasSimulatedCursorPosition() const
    {
        return bHasSimulatedCursorPos;
    }
    FVector2D GetSimulatedCursorPosition() const
    {
        return SimulatedCursorPos;
    }
#endif

    /** Pure pixel-rect helper returning (+1/-1) edge-pan axes within EdgePanZonePx of viewport edges. */
    static FVector2D ComputeEdgePanDirection(const FVector2D& MousePos, const FIntPoint& ViewportSize,
                                             int32 EdgePanZonePx);

    FOnMurimPlayerInputEvent OnMenuRequested;
    FOnMurimPlayerInputEvent OnKeyReferenceRequested;

private:
    void LoadInputAssets();
    void BindCameraActions(class UEnhancedInputComponent* EnhancedInput);
    void BindClockAndShellActions(class UEnhancedInputComponent* EnhancedInput);
    void RegisterRawMouseHandler();
    void UnregisterRawMouseHandler();
    void ClearHeldInputState();
    void PushInputToCameraPawn();
    FVector2D ComputeCurrentEdgePanDirection(bool bOverPanel) const;
    bool HasAnyHoldOrDisabled(Murim::EHold HoldMask) const;
    bool IsCameraAndClockInputBlocked() const;
    bool IsLoadingOrUnfocused() const;

    void HandlePanTriggered(const FInputActionValue& Value);
    void HandlePanCleared(const FInputActionValue& Value);
    void HandlePanFastStarted(const FInputActionValue& Value);
    void HandlePanFastCleared(const FInputActionValue& Value);
    void HandleTurnTriggered(const FInputActionValue& Value);
    void HandleTurnCleared(const FInputActionValue& Value);
    void HandleOrbitStarted(const FInputActionValue& Value);
    void HandleOrbitCleared(const FInputActionValue& Value);
    void HandleLookTriggered(const FInputActionValue& Value);
    void HandleZoomTriggered(const FInputActionValue& Value);
    void HandleHomeStarted(const FInputActionValue& Value);
    void HandleTogglePauseStarted(const FInputActionValue& Value);
    void HandleSpeedSelected(Murim::EClockSpeed Speed);
    void HandleKeyReferenceStarted(const FInputActionValue& Value);
    void HandleMenuStarted(const FInputActionValue& Value);

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> MappingContext;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> PanAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> PanFastAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> TurnAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> OrbitAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> LookAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> ZoomAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> HomeAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> TogglePauseAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> Speed1Action;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> Speed2Action;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> Speed3Action;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> KeyReferenceAction;

    UPROPERTY(Transient)
    TObjectPtr<UInputAction> MenuAction;

    TArray<const IMurimPointerBlocker*> PointerBlockers;
    FVector2D PendingKeyDir = FVector2D::ZeroVector;
    FVector2D PendingOrbitDeltaCounts = FVector2D::ZeroVector;
    double PendingTurnAxis = 0.0;
    double PendingWheelNotches = 0.0;
    bool bAssetsLoaded = false;
    bool bInputMappingEnabled = false;
    bool bFastPanHeld = false;
    bool bOrbitHeld = false;
    bool bPendingHomePressed = false;
    bool bRawMouseRegistered = false;

#if !UE_BUILD_SHIPPING
    bool bHasSimulatedCursorPos = false;
    FVector2D SimulatedCursorPos = FVector2D::ZeroVector;
#endif

#if PLATFORM_WINDOWS
    TSharedPtr<FMurimRawMouseMessageHandler> RawMouseHandler;
#endif
};
