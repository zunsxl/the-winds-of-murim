#include "Player/MurimPlayerController.h"

#include "Camera/MurimCameraPawn.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerInput.h"
#include "GenericPlatform/GenericApplication.h"
#include "GenericPlatform/GenericWindow.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"
#include "Misc/PackageName.h"
#include "Player/MurimPointerBlocker.h"
#include "Widgets/SWindow.h"
#include "World/MurimWorldSubsystem.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <Windows.h>
#include "Windows/HideWindowsPlatformTypes.h"
#include "Windows/WindowsApplication.h"
#endif

namespace
{
template <typename TAsset> TAsset* LoadOptionalAsset(const TCHAR* PackagePath, const TCHAR* ObjectPath)
{
    if (!FPackageName::DoesPackageExist(PackagePath))
    {
        return nullptr;
    }
    return LoadObject<TAsset>(nullptr, ObjectPath);
}
} // namespace

#if PLATFORM_WINDOWS
class FMurimRawMouseMessageHandler final : public IWindowsMessageHandler
{
public:
    explicit FMurimRawMouseMessageHandler(AMurimPlayerController* InOwner) : Owner(InOwner) {}

    virtual bool ProcessMessage(HWND Hwnd, uint32 Msg, WPARAM WParam, LPARAM LParam, int32& OutResult) override
    {
        (void)Hwnd;
        (void)WParam;
        (void)OutResult;
        if (Msg != WM_INPUT || !Owner.IsValid())
        {
            return false;
        }

        UINT DataSize = 0;
        const HRAWINPUT RawHandle = reinterpret_cast<HRAWINPUT>(LParam);
        if (::GetRawInputData(RawHandle, RID_INPUT, nullptr, &DataSize, sizeof(RAWINPUTHEADER)) != 0 || DataSize == 0 ||
            DataSize > sizeof(RAWINPUT))
        {
            return false;
        }

        RAWINPUT RawData;
        if (::GetRawInputData(RawHandle, RID_INPUT, &RawData, &DataSize, sizeof(RAWINPUTHEADER)) != DataSize ||
            RawData.header.dwType != RIM_TYPEMOUSE)
        {
            return false;
        }

        if ((RawData.data.mouse.usFlags & MOUSE_MOVE_ABSOLUTE) == 0)
        {
            const double RightCounts = static_cast<double>(RawData.data.mouse.lLastX);
            const double UpCounts = -static_cast<double>(RawData.data.mouse.lLastY);
            Owner->InjectOrbitRawMouseDelta(FVector2D(RightCounts, UpCounts));
        }
        return false;
    }

private:
    TWeakObjectPtr<AMurimPlayerController> Owner;
};
#endif

AMurimPlayerController::AMurimPlayerController()
{
    bShowMouseCursor = true;
    bEnableClickEvents = false;
    bEnableMouseOverEvents = false;
}

AMurimPlayerController::~AMurimPlayerController() = default;

void AMurimPlayerController::BeginPlay()
{
    Super::BeginPlay();

    if (IsLocalController())
    {
        ApplyGameInputMode();
        RegisterRawMouseHandler();
    }
}

void AMurimPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    UnregisterRawMouseHandler();
    SetInputMappingEnabled(false);
    PointerBlockers.Reset();
    OnMenuRequested.Clear();
    OnKeyReferenceRequested.Clear();

    Super::EndPlay(EndPlayReason);
}

void AMurimPlayerController::SetupInputComponent()
{
    Super::SetupInputComponent();
    LoadInputAssets();

    if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(InputComponent))
    {
        BindCameraActions(EnhancedInput);
        BindClockAndShellActions(EnhancedInput);
    }
}

void AMurimPlayerController::PlayerTick(float DeltaTime)
{
    Super::PlayerTick(DeltaTime);
    PushInputToCameraPawn();
}

void AMurimPlayerController::SetInputMappingEnabled(bool bEnabled)
{
    bInputMappingEnabled = bEnabled;
    if (!bEnabled)
    {
        ClearHeldInputState();
    }

    const ULocalPlayer* LocalPlayer = GetLocalPlayer();
    if (!LocalPlayer || !MappingContext)
    {
        return;
    }

    if (UEnhancedInputLocalPlayerSubsystem* InputSubsystem =
            LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
    {
        if (bEnabled)
        {
            InputSubsystem->AddMappingContext(MappingContext, 0);
        }
        else
        {
            InputSubsystem->RemoveMappingContext(MappingContext);
        }
    }
}

void AMurimPlayerController::ApplyGameInputMode()
{
    FInputModeGameAndUI InputMode;
    InputMode.SetHideCursorDuringCapture(false);
    InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::LockAlways);
    SetInputMode(InputMode);
    bShowMouseCursor = true;
}

void AMurimPlayerController::FlushInputsForFocusLoss()
{
    if (PlayerInput)
    {
        PlayerInput->FlushPressedKeys();
    }
    ClearHeldInputState();

    if (AMurimCameraPawn* CamPawn = Cast<AMurimCameraPawn>(GetPawn()))
    {
        CamPawn->ClearPendingInput();
        CamPawn->GetRig().CancelMotionForFocusLoss();
    }
}

void AMurimPlayerController::RegisterPointerBlocker(const IMurimPointerBlocker* Blocker)
{
    if (Blocker)
    {
        PointerBlockers.AddUnique(Blocker);
    }
}

void AMurimPlayerController::UnregisterPointerBlocker(const IMurimPointerBlocker* Blocker)
{
    PointerBlockers.Remove(Blocker);
}

bool AMurimPlayerController::IsAnyPointerOverPanel() const
{
#if !UE_BUILD_SHIPPING
    int32 ViewportSizeX = 0;
    int32 ViewportSizeY = 0;
    if (bHasSimulatedCursorPos)
    {
        GetViewportSize(ViewportSizeX, ViewportSizeY);
    }
#endif

    for (const IMurimPointerBlocker* Blocker : PointerBlockers)
    {
        if (!Blocker)
        {
            continue;
        }
        if (Blocker->IsPointerOverPanel())
        {
            return true;
        }
#if !UE_BUILD_SHIPPING
        if (bHasSimulatedCursorPos && ViewportSizeX > 0 && ViewportSizeY > 0 &&
            Blocker->ContainsViewportPosition(SimulatedCursorPos, FIntPoint(ViewportSizeX, ViewportSizeY)))
        {
            return true;
        }
#endif
    }
    return false;
}

void AMurimPlayerController::InjectOrbitRawMouseDelta(const FVector2D& DeltaCounts)
{
    if (bOrbitHeld && !IsCameraAndClockInputBlocked())
    {
        PendingOrbitDeltaCounts += DeltaCounts;
    }
}

void AMurimPlayerController::SetOrbitHeldForTest(bool bHeld)
{
    bOrbitHeld = bHeld;
}

#if !UE_BUILD_SHIPPING
void AMurimPlayerController::InjectKeyInput(const FKey& Key, bool bPressed)
{
    if (!IsLocalController() || !Key.IsValid())
    {
        return;
    }

    const EInputEvent Event = bPressed ? IE_Pressed : IE_Released;
    const float Amount = bPressed ? 1.0f : 0.0f;
    InputKey(FInputKeyEventArgs(nullptr, INPUTDEVICEID_NONE, Key, Event, Amount, false, 0u));
}

void AMurimPlayerController::InjectWheelNotches(float Notches)
{
    if (!IsCameraAndClockInputBlocked() && !IsAnyPointerOverPanel())
    {
        PendingWheelNotches += static_cast<double>(Notches);
    }
}

void AMurimPlayerController::SetSimulatedCursorPosition(const FVector2D& ViewportPos)
{
    bHasSimulatedCursorPos = true;
    SimulatedCursorPos = ViewportPos;
}

void AMurimPlayerController::ClearSimulatedCursorPosition()
{
    bHasSimulatedCursorPos = false;
    SimulatedCursorPos = FVector2D::ZeroVector;
}
#endif

FVector2D AMurimPlayerController::ComputeEdgePanDirection(const FVector2D& MousePos, const FIntPoint& ViewportSize,
                                                          int32 EdgePanZonePx)
{
    if (ViewportSize.X <= 0 || ViewportSize.Y <= 0 || EdgePanZonePx <= 0)
    {
        return FVector2D::ZeroVector;
    }

    const double Width = static_cast<double>(ViewportSize.X);
    const double Height = static_cast<double>(ViewportSize.Y);
    if (MousePos.X < 0.0 || MousePos.X >= Width || MousePos.Y < 0.0 || MousePos.Y >= Height)
    {
        return FVector2D::ZeroVector;
    }

    const double Zone = static_cast<double>(EdgePanZonePx);
    FVector2D EdgeDir = FVector2D::ZeroVector;
    if (MousePos.Y < Zone)
    {
        EdgeDir.X += 1.0;
    }
    if (MousePos.Y >= Height - Zone)
    {
        EdgeDir.X -= 1.0;
    }
    if (MousePos.X >= Width - Zone)
    {
        EdgeDir.Y += 1.0;
    }
    if (MousePos.X < Zone)
    {
        EdgeDir.Y -= 1.0;
    }
    return EdgeDir;
}

void AMurimPlayerController::LoadInputAssets()
{
    if (bAssetsLoaded)
    {
        return;
    }
    bAssetsLoaded = true;

    MappingContext =
        LoadOptionalAsset<UInputMappingContext>(TEXT("/Game/Input/IMC_Murim"), TEXT("/Game/Input/IMC_Murim.IMC_Murim"));
    PanAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Pan"), TEXT("/Game/Input/IA_Pan.IA_Pan"));
    PanFastAction =
        LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_PanFast"), TEXT("/Game/Input/IA_PanFast.IA_PanFast"));
    TurnAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Turn"), TEXT("/Game/Input/IA_Turn.IA_Turn"));
    OrbitAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Orbit"), TEXT("/Game/Input/IA_Orbit.IA_Orbit"));
    LookAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Look"), TEXT("/Game/Input/IA_Look.IA_Look"));
    ZoomAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Zoom"), TEXT("/Game/Input/IA_Zoom.IA_Zoom"));
    HomeAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Home"), TEXT("/Game/Input/IA_Home.IA_Home"));
    TogglePauseAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_TogglePause"),
                                                        TEXT("/Game/Input/IA_TogglePause.IA_TogglePause"));
    Speed1Action =
        LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Speed1"), TEXT("/Game/Input/IA_Speed1.IA_Speed1"));
    Speed2Action =
        LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Speed2"), TEXT("/Game/Input/IA_Speed2.IA_Speed2"));
    Speed3Action =
        LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Speed3"), TEXT("/Game/Input/IA_Speed3.IA_Speed3"));
    KeyReferenceAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_KeyReference"),
                                                         TEXT("/Game/Input/IA_KeyReference.IA_KeyReference"));
    MenuAction = LoadOptionalAsset<UInputAction>(TEXT("/Game/Input/IA_Menu"), TEXT("/Game/Input/IA_Menu.IA_Menu"));
}

void AMurimPlayerController::BindCameraActions(UEnhancedInputComponent* EnhancedInput)
{
    if (PanAction)
    {
        EnhancedInput->BindAction(PanAction, ETriggerEvent::Triggered, this,
                                  &AMurimPlayerController::HandlePanTriggered);
        EnhancedInput->BindAction(PanAction, ETriggerEvent::Completed, this, &AMurimPlayerController::HandlePanCleared);
        EnhancedInput->BindAction(PanAction, ETriggerEvent::Canceled, this, &AMurimPlayerController::HandlePanCleared);
    }
    if (PanFastAction)
    {
        EnhancedInput->BindAction(PanFastAction, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandlePanFastStarted);
        EnhancedInput->BindAction(PanFastAction, ETriggerEvent::Triggered, this,
                                  &AMurimPlayerController::HandlePanFastStarted);
        EnhancedInput->BindAction(PanFastAction, ETriggerEvent::Completed, this,
                                  &AMurimPlayerController::HandlePanFastCleared);
        EnhancedInput->BindAction(PanFastAction, ETriggerEvent::Canceled, this,
                                  &AMurimPlayerController::HandlePanFastCleared);
    }
    if (TurnAction)
    {
        EnhancedInput->BindAction(TurnAction, ETriggerEvent::Triggered, this,
                                  &AMurimPlayerController::HandleTurnTriggered);
        EnhancedInput->BindAction(TurnAction, ETriggerEvent::Completed, this,
                                  &AMurimPlayerController::HandleTurnCleared);
        EnhancedInput->BindAction(TurnAction, ETriggerEvent::Canceled, this,
                                  &AMurimPlayerController::HandleTurnCleared);
    }
    if (OrbitAction)
    {
        EnhancedInput->BindAction(OrbitAction, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleOrbitStarted);
        EnhancedInput->BindAction(OrbitAction, ETriggerEvent::Completed, this,
                                  &AMurimPlayerController::HandleOrbitCleared);
        EnhancedInput->BindAction(OrbitAction, ETriggerEvent::Canceled, this,
                                  &AMurimPlayerController::HandleOrbitCleared);
    }
    if (LookAction)
    {
        EnhancedInput->BindAction(LookAction, ETriggerEvent::Triggered, this,
                                  &AMurimPlayerController::HandleLookTriggered);
    }
    if (ZoomAction)
    {
        EnhancedInput->BindAction(ZoomAction, ETriggerEvent::Triggered, this,
                                  &AMurimPlayerController::HandleZoomTriggered);
    }
    if (HomeAction)
    {
        EnhancedInput->BindAction(HomeAction, ETriggerEvent::Started, this, &AMurimPlayerController::HandleHomeStarted);
    }
}

void AMurimPlayerController::BindClockAndShellActions(UEnhancedInputComponent* EnhancedInput)
{
    if (TogglePauseAction)
    {
        EnhancedInput->BindAction(TogglePauseAction, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleTogglePauseStarted);
    }
    if (Speed1Action)
    {
        EnhancedInput->BindAction(Speed1Action, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleSpeedSelected, Murim::EClockSpeed::Ordinary);
    }
    if (Speed2Action)
    {
        EnhancedInput->BindAction(Speed2Action, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleSpeedSelected, Murim::EClockSpeed::Fast);
    }
    if (Speed3Action)
    {
        EnhancedInput->BindAction(Speed3Action, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleSpeedSelected, Murim::EClockSpeed::Fastest);
    }
    if (KeyReferenceAction)
    {
        EnhancedInput->BindAction(KeyReferenceAction, ETriggerEvent::Started, this,
                                  &AMurimPlayerController::HandleKeyReferenceStarted);
    }
    if (MenuAction)
    {
        EnhancedInput->BindAction(MenuAction, ETriggerEvent::Started, this, &AMurimPlayerController::HandleMenuStarted);
    }
}

void AMurimPlayerController::RegisterRawMouseHandler()
{
#if PLATFORM_WINDOWS
    if (bRawMouseRegistered || !FSlateApplication::IsInitialized() || FSlateApplication::Get().IsRenderingOffScreen())
    {
        return;
    }

    const UWorld* World = GetWorld();
    UGameViewportClient* Viewport = World ? World->GetGameViewport() : nullptr;
    TSharedPtr<SWindow> Window = Viewport ? Viewport->GetWindow() : nullptr;
    if (!Window.IsValid() || !Window->GetNativeWindow().IsValid() ||
        Window->GetNativeWindow()->GetOSWindowHandle() == nullptr)
    {
        return;
    }

    const TSharedPtr<GenericApplication> GenericApp = FSlateApplication::Get().GetPlatformApplication();
    if (!GenericApp.IsValid())
    {
        return;
    }

    FWindowsApplication* WindowsApp = static_cast<FWindowsApplication*>(GenericApp.Get());
    RawMouseHandler = MakeShared<FMurimRawMouseMessageHandler>(this);
    WindowsApp->AddMessageHandler(*RawMouseHandler);

    RAWINPUTDEVICE MouseDevice{};
    MouseDevice.usUsagePage = 0x01;
    MouseDevice.usUsage = 0x02;
    MouseDevice.dwFlags = 0; // Do not pass RIDEV_NOLEGACY so standard cursor/UI messages continue.
    MouseDevice.hwndTarget = nullptr;
    ::RegisterRawInputDevices(&MouseDevice, 1, sizeof(MouseDevice));

    bRawMouseRegistered = true;
#endif
}

void AMurimPlayerController::UnregisterRawMouseHandler()
{
#if PLATFORM_WINDOWS
    if (!bRawMouseRegistered)
    {
        return;
    }
    if (FSlateApplication::IsInitialized() && !FSlateApplication::Get().IsRenderingOffScreen() &&
        RawMouseHandler.IsValid())
    {
        const TSharedPtr<GenericApplication> GenericApp = FSlateApplication::Get().GetPlatformApplication();
        if (GenericApp.IsValid())
        {
            FWindowsApplication* WindowsApp = static_cast<FWindowsApplication*>(GenericApp.Get());
            WindowsApp->RemoveMessageHandler(*RawMouseHandler);
        }
    }
    RawMouseHandler.Reset();
    bRawMouseRegistered = false;
#endif
}

void AMurimPlayerController::ClearHeldInputState()
{
    PendingKeyDir = FVector2D::ZeroVector;
    PendingOrbitDeltaCounts = FVector2D::ZeroVector;
    PendingTurnAxis = 0.0;
    PendingWheelNotches = 0.0;
    bFastPanHeld = false;
    bOrbitHeld = false;
    bPendingHomePressed = false;
}

void AMurimPlayerController::PushInputToCameraPawn()
{
    AMurimCameraPawn* CamPawn = Cast<AMurimCameraPawn>(GetPawn());
    if (!CamPawn)
    {
        return;
    }

    if (IsCameraAndClockInputBlocked())
    {
        ClearHeldInputState();
        CamPawn->SetContinuousInput(FMurimCameraRigInput());
        return;
    }

    const bool bOverPanel = IsAnyPointerOverPanel();
    FMurimCameraRigInput Continuous;
    Continuous.KeyDir = PendingKeyDir;
    Continuous.EdgeDir = ComputeCurrentEdgePanDirection(bOverPanel);
    Continuous.TurnAxis = PendingTurnAxis;
    Continuous.bFastPanHeld = bFastPanHeld;
    Continuous.bOrbitHeld = bOrbitHeld;
    Continuous.bPointerOverPanel = bOverPanel;
    CamPawn->SetContinuousInput(Continuous);

    if (!PendingOrbitDeltaCounts.IsNearlyZero())
    {
        CamPawn->AddOrbitDeltaCounts(PendingOrbitDeltaCounts);
        PendingOrbitDeltaCounts = FVector2D::ZeroVector;
    }
    if (!FMath::IsNearlyZero(PendingWheelNotches))
    {
        CamPawn->AddWheelNotches(PendingWheelNotches);
        PendingWheelNotches = 0.0;
    }
    if (bPendingHomePressed)
    {
        CamPawn->TriggerHome();
        bPendingHomePressed = false;
    }
}

FVector2D AMurimPlayerController::ComputeCurrentEdgePanDirection(bool bOverPanel) const
{
    if (bOverPanel || bOrbitHeld || !IsLocalController())
    {
        return FVector2D::ZeroVector;
    }

    float MouseX = 0.0f;
    float MouseY = 0.0f;
    int32 SizeX = 0;
    int32 SizeY = 0;
#if !UE_BUILD_SHIPPING
    if (bHasSimulatedCursorPos)
    {
        MouseX = static_cast<float>(SimulatedCursorPos.X);
        MouseY = static_cast<float>(SimulatedCursorPos.Y);
    }
    else
#endif
    if (!GetMousePosition(MouseX, MouseY))
    {
        return FVector2D::ZeroVector;
    }
    GetViewportSize(SizeX, SizeY);

    int32 EdgePanZonePx = 6;
    if (const UWorld* World = GetWorld())
    {
        if (const UMurimWorldSubsystem* WorldSubsystem = World->GetSubsystem<UMurimWorldSubsystem>())
        {
            EdgePanZonePx = WorldSubsystem->GetCameraConfig().EdgePanZonePx;
        }
    }

    return ComputeEdgePanDirection(FVector2D(MouseX, MouseY), FIntPoint(SizeX, SizeY), EdgePanZonePx);
}

bool AMurimPlayerController::HasAnyHoldOrDisabled(Murim::EHold HoldMask) const
{
    if (!bInputMappingEnabled)
    {
        return true;
    }

    const UWorld* World = GetWorld();
    const UMurimWorldSubsystem* WorldSubsystem = World ? World->GetSubsystem<UMurimWorldSubsystem>() : nullptr;
    return WorldSubsystem && EnumHasAnyFlags(WorldSubsystem->GetHolds(), HoldMask);
}

bool AMurimPlayerController::IsCameraAndClockInputBlocked() const
{
    return HasAnyHoldOrDisabled(Murim::EHold::Loading | Murim::EHold::Menu | Murim::EHold::Unfocused);
}

bool AMurimPlayerController::IsLoadingOrUnfocused() const
{
    return HasAnyHoldOrDisabled(Murim::EHold::Loading | Murim::EHold::Unfocused);
}

void AMurimPlayerController::HandlePanTriggered(const FInputActionValue& Value)
{
    if (IsCameraAndClockInputBlocked())
    {
        PendingKeyDir = FVector2D::ZeroVector;
        return;
    }

    // UE Enhanced Input convention: X = right/left (D/A), Y = forward/back (W/S).
    const FVector2D Axis = Value.Get<FVector2D>();
    PendingKeyDir = FVector2D(Axis.Y, Axis.X);
}

void AMurimPlayerController::HandlePanCleared(const FInputActionValue& Value)
{
    (void)Value;
    PendingKeyDir = FVector2D::ZeroVector;
}

void AMurimPlayerController::HandlePanFastStarted(const FInputActionValue& Value)
{
    (void)Value;
    bFastPanHeld = !IsCameraAndClockInputBlocked();
}

void AMurimPlayerController::HandlePanFastCleared(const FInputActionValue& Value)
{
    (void)Value;
    bFastPanHeld = false;
}

void AMurimPlayerController::HandleTurnTriggered(const FInputActionValue& Value)
{
    PendingTurnAxis = IsCameraAndClockInputBlocked() ? 0.0 : static_cast<double>(Value.Get<float>());
}

void AMurimPlayerController::HandleTurnCleared(const FInputActionValue& Value)
{
    (void)Value;
    PendingTurnAxis = 0.0;
}

void AMurimPlayerController::HandleOrbitStarted(const FInputActionValue& Value)
{
    (void)Value;
    if (!IsCameraAndClockInputBlocked() && !IsAnyPointerOverPanel())
    {
        bOrbitHeld = true;
    }
}

void AMurimPlayerController::HandleOrbitCleared(const FInputActionValue& Value)
{
    (void)Value;
    bOrbitHeld = false;
}

void AMurimPlayerController::HandleLookTriggered(const FInputActionValue& Value)
{
    if (bRawMouseRegistered || !bOrbitHeld || IsCameraAndClockInputBlocked())
    {
        return;
    }

    const FVector2D Delta = Value.Get<FVector2D>();
    PendingOrbitDeltaCounts += Delta;
}

void AMurimPlayerController::HandleZoomTriggered(const FInputActionValue& Value)
{
    if (!IsCameraAndClockInputBlocked() && !IsAnyPointerOverPanel())
    {
        PendingWheelNotches += static_cast<double>(Value.Get<float>());
    }
}

void AMurimPlayerController::HandleHomeStarted(const FInputActionValue& Value)
{
    (void)Value;
    if (!IsCameraAndClockInputBlocked())
    {
        bPendingHomePressed = true;
    }
}

void AMurimPlayerController::HandleTogglePauseStarted(const FInputActionValue& Value)
{
    (void)Value;
    if (IsCameraAndClockInputBlocked())
    {
        return;
    }
    if (UMurimWorldSubsystem* WorldSubsystem = GetWorld() ? GetWorld()->GetSubsystem<UMurimWorldSubsystem>() : nullptr)
    {
        WorldSubsystem->TogglePause();
    }
}

void AMurimPlayerController::HandleSpeedSelected(Murim::EClockSpeed Speed)
{
    if (IsCameraAndClockInputBlocked())
    {
        return;
    }
    if (UMurimWorldSubsystem* WorldSubsystem = GetWorld() ? GetWorld()->GetSubsystem<UMurimWorldSubsystem>() : nullptr)
    {
        WorldSubsystem->SelectSpeed(Speed);
    }
}

void AMurimPlayerController::HandleKeyReferenceStarted(const FInputActionValue& Value)
{
    (void)Value;
    if (!IsCameraAndClockInputBlocked())
    {
        OnKeyReferenceRequested.Broadcast();
    }
}

void AMurimPlayerController::HandleMenuStarted(const FInputActionValue& Value)
{
    (void)Value;
    if (!IsLoadingOrUnfocused())
    {
        OnMenuRequested.Broadcast();
    }
}
