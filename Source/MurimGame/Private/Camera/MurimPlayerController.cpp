#include "Camera/MurimPlayerController.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimCameraRig.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Framework/Application/SlateApplication.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Settings/MurimUserSettings.h"
#include "UnrealClient.h"
#include "Widgets/SWindow.h"

namespace
{
UInputAction* MakeAction(UObject* Outer, const TCHAR* Name, EInputActionValueType ValueType,
                         TArray<TObjectPtr<UInputAction>>& List)
{
	UInputAction* Action = NewObject<UInputAction>(Outer, FName(Name));
	Action->ValueType = ValueType;
	List.Add(Action);
	return Action;
}

void MapKeyWithSwizzleNegate(UInputMappingContext* Context, UInputAction* Action, FKey Key, bool bSwizzle, bool bNegate)
{
	FEnhancedActionKeyMapping& Mapping = Context->MapKey(Action, Key);
	if (bSwizzle)
	{
		UInputModifierSwizzleAxis* Swizzle = NewObject<UInputModifierSwizzleAxis>(Context);
		Swizzle->Order = EInputAxisSwizzle::YXZ;
		Mapping.Modifiers.Add(Swizzle);
	}
	if (bNegate)
	{
		Mapping.Modifiers.Add(NewObject<UInputModifierNegate>(Context));
	}
}

int32 QuantizeSignedAxis(float Val)
{
	if (Val > 0.25f)
	{
		return 1;
	}
	if (Val < -0.25f)
	{
		return -1;
	}
	return 0;
}
} // namespace

AMurimPlayerController::AMurimPlayerController()
{
	bShowMouseCursor = true;
	bEnableClickEvents = true;
	bEnableMouseOverEvents = true;
	bAutoManageActiveCameraTarget = false;
}

void AMurimPlayerController::BeginPlay()
{
	Super::BeginPlay();
	UMurimConfigFileLoader::LoadCameraConfig(CachedCameraConfig);

	CreateProgrammaticInputAssets();
	if (!PlayerInput)
	{
		InitInputSystem();
	}
	RefreshInputMappingPriority();

	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			if (AMurimCameraRig* Rig = GM->GetCameraRig())
			{
				SetCameraRig(Rig);
			}
		}
	}

	FInputModeGameAndUI InputMode;
	InputMode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	InputMode.SetHideCursorDuringCapture(false);
	SetInputMode(InputMode);

	if (FSlateApplication::IsInitialized())
	{
		FSlateApplication::Get().OnApplicationActivationStateChanged().AddUObject(
		    this, &AMurimPlayerController::HandleApplicationActivationChanged);
	}
	FViewport::ViewportResizedEvent.AddUObject(this, &AMurimPlayerController::HandleViewportResized);
}

void AMurimPlayerController::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (FSlateApplication::IsInitialized())
	{
		FSlateApplication::Get().OnApplicationActivationStateChanged().RemoveAll(this);
	}
	FViewport::ViewportResizedEvent.RemoveAll(this);

	if (UEnhancedInputComponent* EnhancedComp = Cast<UEnhancedInputComponent>(InputComponent))
	{
		EnhancedComp->ClearActionBindings();
	}

	Super::EndPlay(EndPlayReason);
}

void AMurimPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	CreateProgrammaticInputAssets();
	BindEnhancedInputActions();
}

void AMurimPlayerController::CreateProgrammaticInputAssets()
{
	if (bInputAssetsCreated)
	{
		return;
	}
	bInputAssetsCreated = true;

	LiveValleyMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_LiveValley"));
	ModalUiMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_ModalUI"));

	IaCameraPan = MakeAction(this, TEXT("IA_CameraPan"), EInputActionValueType::Axis2D, RegisteredActions);
	IaCameraShiftBoost =
	    MakeAction(this, TEXT("IA_CameraShiftBoost"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraDragPan = MakeAction(this, TEXT("IA_CameraDragPan"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraYaw = MakeAction(this, TEXT("IA_CameraYaw"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraDragRotateTilt =
	    MakeAction(this, TEXT("IA_CameraDragRotateTilt"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraPitch = MakeAction(this, TEXT("IA_CameraPitch"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraZoom = MakeAction(this, TEXT("IA_CameraZoom"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraResetHome = MakeAction(this, TEXT("IA_CameraResetHome"), EInputActionValueType::Boolean, RegisteredActions);
	IaClockPause = MakeAction(this, TEXT("IA_ClockPause"), EInputActionValueType::Boolean, RegisteredActions);
	IaClockSpeed1 = MakeAction(this, TEXT("IA_ClockSpeed1"), EInputActionValueType::Boolean, RegisteredActions);
	IaClockSpeed2 = MakeAction(this, TEXT("IA_ClockSpeed2"), EInputActionValueType::Boolean, RegisteredActions);
	IaClockSpeed3 = MakeAction(this, TEXT("IA_ClockSpeed3"), EInputActionValueType::Boolean, RegisteredActions);
	IaToggleHud = MakeAction(this, TEXT("IA_ToggleHud"), EInputActionValueType::Boolean, RegisteredActions);
	IaSystemMenu = MakeAction(this, TEXT("IA_SystemMenu"), EInputActionValueType::Boolean, RegisteredActions);
	IaModalConsume = NewObject<UInputAction>(this, TEXT("IA_ModalConsume"));
	IaModalConsume->ValueType = EInputActionValueType::Boolean;

	BuildLiveValleyMappings();
	BuildModalUiMappings();
}

void AMurimPlayerController::BuildLiveValleyMappings()
{
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::D, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::Right, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::A, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::Left, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::W, true, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::Up, true, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::S, true, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPan, EKeys::Down, true, true);

	LiveValleyMappingContext->MapKey(IaCameraShiftBoost, EKeys::LeftShift);
	LiveValleyMappingContext->MapKey(IaCameraShiftBoost, EKeys::RightShift);
	LiveValleyMappingContext->MapKey(IaCameraDragPan, EKeys::RightMouseButton);
	LiveValleyMappingContext->MapKey(IaCameraDragRotateTilt, EKeys::MiddleMouseButton);

	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraYaw, EKeys::E, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraYaw, EKeys::Q, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPitch, EKeys::R, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPitch, EKeys::F, false, true);

	LiveValleyMappingContext->MapKey(IaCameraZoom, EKeys::MouseWheelAxis);
	LiveValleyMappingContext->MapKey(IaCameraResetHome, EKeys::Home);
	LiveValleyMappingContext->MapKey(IaClockPause, EKeys::SpaceBar);
	LiveValleyMappingContext->MapKey(IaClockSpeed1, EKeys::One);
	LiveValleyMappingContext->MapKey(IaClockSpeed2, EKeys::Two);
	LiveValleyMappingContext->MapKey(IaClockSpeed3, EKeys::Three);
	LiveValleyMappingContext->MapKey(IaToggleHud, EKeys::F10);
	LiveValleyMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
}

void AMurimPlayerController::BuildModalUiMappings()
{
	const FKey BlockedKeys[] = {EKeys::W,
	                            EKeys::A,
	                            EKeys::S,
	                            EKeys::D,
	                            EKeys::Up,
	                            EKeys::Down,
	                            EKeys::Left,
	                            EKeys::Right,
	                            EKeys::Q,
	                            EKeys::E,
	                            EKeys::R,
	                            EKeys::F,
	                            EKeys::LeftShift,
	                            EKeys::RightShift,
	                            EKeys::Home,
	                            EKeys::SpaceBar,
	                            EKeys::One,
	                            EKeys::Two,
	                            EKeys::Three,
	                            EKeys::F10,
	                            EKeys::RightMouseButton,
	                            EKeys::MiddleMouseButton,
	                            EKeys::MouseWheelAxis};
	for (const FKey& Key : BlockedKeys)
	{
		ModalUiMappingContext->MapKey(IaModalConsume, Key);
	}
	ModalUiMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
}

void AMurimPlayerController::BindEnhancedInputActions()
{
	UEnhancedInputComponent* EnhancedComp = Cast<UEnhancedInputComponent>(InputComponent);
	if (!EnhancedComp)
	{
		return;
	}

	EnhancedComp->BindAction(IaCameraPan, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionPan);
	EnhancedComp->BindAction(IaCameraPan, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionPan);
	EnhancedComp->BindAction(IaCameraShiftBoost, ETriggerEvent::Triggered, this,
	                         &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaCameraShiftBoost, ETriggerEvent::Completed, this,
	                         &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaCameraDragPan, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionDragPan);
	EnhancedComp->BindAction(IaCameraDragPan, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionDragPan);
	EnhancedComp->BindAction(IaCameraYaw, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionYaw);
	EnhancedComp->BindAction(IaCameraYaw, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionYaw);
	EnhancedComp->BindAction(IaCameraDragRotateTilt, ETriggerEvent::Started, this,
	                         &AMurimPlayerController::OnActionDragRotateTilt);
	EnhancedComp->BindAction(IaCameraDragRotateTilt, ETriggerEvent::Completed, this,
	                         &AMurimPlayerController::OnActionDragRotateTilt);
	EnhancedComp->BindAction(IaCameraPitch, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionPitch);
	EnhancedComp->BindAction(IaCameraPitch, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionPitch);
	EnhancedComp->BindAction(IaCameraZoom, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionZoom);
	EnhancedComp->BindAction(IaCameraResetHome, ETriggerEvent::Started, this,
	                         &AMurimPlayerController::OnActionResetHome);
	EnhancedComp->BindAction(IaClockPause, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockPause);
	EnhancedComp->BindAction(IaClockSpeed1, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed1);
	EnhancedComp->BindAction(IaClockSpeed2, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed2);
	EnhancedComp->BindAction(IaClockSpeed3, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed3);
	EnhancedComp->BindAction(IaToggleHud, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionToggleHud);
	EnhancedComp->BindAction(IaSystemMenu, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionSystemMenu);
}

void AMurimPlayerController::RefreshInputMappingPriority()
{
	ULocalPlayer* LP = GetLocalPlayer();
	if (!LP)
	{
		return;
	}
	UEnhancedInputLocalPlayerSubsystem* InputSubsystem = LP->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>();
	if (!InputSubsystem)
	{
		return;
	}

	InputSubsystem->RemoveMappingContext(LiveValleyMappingContext);
	InputSubsystem->RemoveMappingContext(ModalUiMappingContext);
	InputSubsystem->AddMappingContext(LiveValleyMappingContext, MurimInputConstants::LiveValleyPriority);
	if (SessionState != EMurimGameSessionState::LiveValley)
	{
		InputSubsystem->AddMappingContext(ModalUiMappingContext, MurimInputConstants::ModalUiPriority);
	}
}

void AMurimPlayerController::SetCameraRig(AMurimCameraRig* InRig)
{
	CachedCameraRig = InRig;
	if (InRig)
	{
		SetViewTarget(InRig);
	}
}

void AMurimPlayerController::SetInputModeState(EMurimGameSessionState NewState)
{
	SessionState = NewState;
	if (SessionState != EMurimGameSessionState::LiveValley)
	{
		ClearHeldInputs();
	}
	RefreshInputMappingPriority();
}

void AMurimPlayerController::SetPointerOverHud(bool bInOverHud)
{
	bPointerOverHud = bInOverHud;
	if (bPointerOverHud)
	{
		bRmbHeld = false;
		bMmbHeld = false;
		bHasPrevDragCursor = false;
		PendingWheelNotches = 0.0;
		UpdateCameraDragCursorState();
	}
}

void AMurimPlayerController::ClearHeldInputs()
{
	HeldForwardAxis = 0;
	HeldRightAxis = 0;
	HeldYawAxis = 0;
	HeldPitchAxis = 0;
	bShiftHeld = false;
	bRmbHeld = false;
	bMmbHeld = false;
	bHasPrevDragCursor = false;
	SyntheticDragDeltaPx = FVector2D::ZeroVector;
	PendingWheelNotches = 0.0;
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::SimulateApplicationFocusChanged(bool bIsFocused)
{
	HandleApplicationActivationChanged(bIsFocused);
}

void AMurimPlayerController::InjectSyntheticKeyAxis(int32 Forward, int32 Right, int32 Yaw, int32 Pitch, bool bShift)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	HeldForwardAxis = FMath::Clamp(Forward, -1, 1);
	HeldRightAxis = FMath::Clamp(Right, -1, 1);
	HeldYawAxis = FMath::Clamp(Yaw, -1, 1);
	HeldPitchAxis = FMath::Clamp(Pitch, -1, 1);
	bShiftHeld = bShift;
}

void AMurimPlayerController::InjectSyntheticMouseDrag(bool bRmb, bool bMmb, const FVector2D& DeltaPx)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	bRmbHeld = bRmb;
	bMmbHeld = bMmb;
	SyntheticDragDeltaPx += DeltaPx;
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::InjectSyntheticWheelNotches(float Notches)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	PendingWheelNotches += static_cast<double>(Notches);
}

void AMurimPlayerController::PlayerTick(float DeltaTime)
{
	if (PlayerInput)
	{
		Super::PlayerTick(DeltaTime);
	}

	AMurimCameraRig* Rig = CachedCameraRig.Get();
	if (!Rig || !IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}

	FMurimCameraInput CamIn;
	CamIn.ForwardAxis = HeldForwardAxis;
	CamIn.RightAxis = HeldRightAxis;
	CamIn.YawAxis = HeldYawAxis;
	CamIn.PitchAxis = HeldPitchAxis;
	CamIn.bShiftHeld = bShiftHeld;
	CamIn.WheelDeltaNotches = PendingWheelNotches;
	PendingWheelNotches = 0.0;

	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		CamIn.Sensitivity = static_cast<double>(Settings->GetCameraSensitivity());
		if (IsEdgePanAllowed())
		{
			ComputeEdgePanInput(CamIn.EdgePanX, CamIn.EdgePanY);
		}
	}

	if (!bPointerOverHud && (bRmbHeld || bMmbHeld))
	{
		if (bRmbHeld)
		{
			ComputeRmbGroundDelta(CamIn.RmbGroundHitDeltaXCm, CamIn.RmbGroundHitDeltaYCm);
		}
		if (bMmbHeld)
		{
			ComputeMmbDragDelta(CamIn.MmbDeltaXPx, CamIn.MmbDeltaYPx);
		}
		SyntheticDragDeltaPx = FVector2D::ZeroVector;
	}

	Rig->StepCamera(DeltaTime, CamIn);
}

void AMurimPlayerController::ComputeEdgePanInput(double& OutEdgeX, double& OutEdgeY) const
{
	int32 ViewW = 0;
	int32 ViewH = 0;
	GetViewportSize(ViewW, ViewH);
	if (ViewW <= 0 || ViewH <= 0)
	{
		return;
	}

	double MouseX = 0.0;
	double MouseY = 0.0;
	if (!GetMousePosition(MouseX, MouseY))
	{
		return;
	}
	if (MouseX < 0.0 || MouseY < 0.0 || MouseX >= static_cast<double>(ViewW) || MouseY >= static_cast<double>(ViewH))
	{
		return;
	}

	const double Band = CachedCameraConfig.EdgePanTriggerBandPx;
	if (MouseX <= Band)
	{
		OutEdgeX = -1.0;
	}
	else if (MouseX >= static_cast<double>(ViewW) - Band)
	{
		OutEdgeX = 1.0;
	}

	if (MouseY <= Band)
	{
		OutEdgeY = 1.0;
	}
	else if (MouseY >= static_cast<double>(ViewH) - Band)
	{
		OutEdgeY = -1.0;
	}
}

void AMurimPlayerController::ComputeRmbGroundDelta(double& OutDeltaXCm, double& OutDeltaYCm)
{
	AMurimCameraRig* Rig = CachedCameraRig.Get();
	if (!Rig)
	{
		return;
	}

	FVector2D CurrPx = PrevDragCursorPx;
	if (!SyntheticDragDeltaPx.IsZero())
	{
		int32 ViewW = 0;
		int32 ViewH = 0;
		GetViewportSize(ViewW, ViewH);
		const FVector2D CenterPx(ViewW > 0 ? ViewW * 0.5f : 960.0f, ViewH > 0 ? ViewH * 0.5f : 540.0f);
		PrevDragCursorPx = CenterPx;
		CurrPx = CenterPx + SyntheticDragDeltaPx;
		bHasPrevDragCursor = true;
	}
	else
	{
		double MouseX = 0.0;
		double MouseY = 0.0;
		if (!GetMousePosition(MouseX, MouseY))
		{
			return;
		}
		CurrPx = FVector2D(MouseX, MouseY);
		if (!bHasPrevDragCursor)
		{
			PrevDragCursorPx = CurrPx;
			bHasPrevDragCursor = true;
			return;
		}
	}

	FVector PrevOrigin = FVector::ZeroVector;
	FVector PrevDir = FVector::ZeroVector;
	FVector CurrOrigin = FVector::ZeroVector;
	FVector CurrDir = FVector::ZeroVector;
	if (DeprojectScreenPositionToWorld(PrevDragCursorPx.X, PrevDragCursorPx.Y, PrevOrigin, PrevDir) &&
	    DeprojectScreenPositionToWorld(CurrPx.X, CurrPx.Y, CurrOrigin, CurrDir))
	{
		FVector PrevHit = FVector::ZeroVector;
		FVector CurrHit = FVector::ZeroVector;
		if (Rig->RaycastGroundPlane(PrevOrigin, PrevDir, PrevHit) &&
		    Rig->RaycastGroundPlane(CurrOrigin, CurrDir, CurrHit))
		{
			OutDeltaXCm = static_cast<double>(CurrHit.X - PrevHit.X);
			OutDeltaYCm = static_cast<double>(CurrHit.Y - PrevHit.Y);
		}
	}
	PrevDragCursorPx = CurrPx;
}

void AMurimPlayerController::ComputeMmbDragDelta(double& OutDeltaXPx, double& OutDeltaYPx)
{
	if (!SyntheticDragDeltaPx.IsZero())
	{
		OutDeltaXPx = static_cast<double>(SyntheticDragDeltaPx.X);
		OutDeltaYPx = static_cast<double>(SyntheticDragDeltaPx.Y);
		return;
	}
	double MouseX = 0.0;
	double MouseY = 0.0;
	if (!GetMousePosition(MouseX, MouseY))
	{
		return;
	}
	if (bHasPrevDragCursor)
	{
		OutDeltaXPx = MouseX - static_cast<double>(PrevDragCursorPx.X);
		OutDeltaYPx = MouseY - static_cast<double>(PrevDragCursorPx.Y);
	}
	PrevDragCursorPx = FVector2D(MouseX, MouseY);
	bHasPrevDragCursor = true;
}

bool AMurimPlayerController::IsEdgePanAllowed() const
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return false;
	}
#if !UE_BUILD_SHIPPING
	if (const UGameInstance* GI = GetGameInstance())
	{
		if (const UMurimPlaytestHookSubsystem* PlaytestHooks = GI->GetSubsystem<UMurimPlaytestHookSubsystem>())
		{
			if (PlaytestHooks->IsScriptRunning())
			{
				return false;
			}
		}
	}
#endif
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	return !Settings || Settings->IsScreenEdgePanningEnabled();
}

void AMurimPlayerController::UpdateCameraDragCursorState()
{
	const bool bNewDrag = IsLiveValleyInputEnabled() && bWindowFocused && !bPointerOverHud && (bRmbHeld || bMmbHeld);
	if (bNewDrag != bCameraDragActive)
	{
		bCameraDragActive = bNewDrag;
		CameraDragStateChangedDelegate.Broadcast(bCameraDragActive);
	}
}

void AMurimPlayerController::HandleApplicationActivationChanged(bool bIsFocused)
{
	bWindowFocused = bIsFocused;
	if (!bIsFocused)
	{
		ClearHeldInputs();
		if (UWorld* World = GetWorld())
		{
			if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
			{
				TimeWeather->HandleApplicationFocusLost();
			}
		}
	}
}

void AMurimPlayerController::HandleViewportResized(FViewport* InViewport, uint32 ResizeFlags)
{
	if (!InViewport || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings || Settings->GetWindowMode() != EMurimWindowModeOption::Windowed)
	{
		return;
	}
	const FIntPoint Size = InViewport->GetSizeXY();
	const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(Size);
	if (Size.X > 0 && Size.Y > 0 && Clamped != Size)
	{
		if (TSharedPtr<SWindow> Window = GEngine->GameViewport->GetWindow())
		{
			Window->Resize(FVector2D(static_cast<float>(Clamped.X), static_cast<float>(Clamped.Y)));
		}
	}
}

void AMurimPlayerController::OnActionPan(const FInputActionValue& Value)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	HeldRightAxis = QuantizeSignedAxis(Axis.X);
	HeldForwardAxis = QuantizeSignedAxis(Axis.Y);
}

void AMurimPlayerController::OnActionShift(const FInputActionValue& Value)
{
	bShiftHeld = IsLiveValleyInputEnabled() && bWindowFocused && Value.Get<bool>();
}

void AMurimPlayerController::OnActionDragPan(const FInputActionValue& Value)
{
	const bool bPressed = Value.Get<bool>() && IsLiveValleyInputEnabled() && bWindowFocused && !bPointerOverHud;
	bRmbHeld = bPressed;
	if (!bRmbHeld && !bMmbHeld)
	{
		bHasPrevDragCursor = false;
	}
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::OnActionYaw(const FInputActionValue& Value)
{
	HeldYawAxis = (IsLiveValleyInputEnabled() && bWindowFocused) ? QuantizeSignedAxis(Value.Get<float>()) : 0;
}

void AMurimPlayerController::OnActionDragRotateTilt(const FInputActionValue& Value)
{
	const bool bPressed = Value.Get<bool>() && IsLiveValleyInputEnabled() && bWindowFocused && !bPointerOverHud;
	bMmbHeld = bPressed;
	if (!bRmbHeld && !bMmbHeld)
	{
		bHasPrevDragCursor = false;
	}
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::OnActionPitch(const FInputActionValue& Value)
{
	HeldPitchAxis = (IsLiveValleyInputEnabled() && bWindowFocused) ? QuantizeSignedAxis(Value.Get<float>()) : 0;
}

void AMurimPlayerController::OnActionZoom(const FInputActionValue& Value)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	PendingWheelNotches += static_cast<double>(Value.Get<float>());
}

void AMurimPlayerController::OnActionResetHome()
{
	if (IsLiveValleyInputEnabled() && bWindowFocused && CachedCameraRig.IsValid())
	{
		CachedCameraRig->RequestHomeTransition();
	}
}

void AMurimPlayerController::OnActionClockPause()
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->TogglePause();
		}
	}
}

void AMurimPlayerController::ApplyClockSpeedInput(EMurimClockSpeed Speed)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->SetSpeed(Speed);
		}
	}
}

void AMurimPlayerController::OnActionClockSpeed1()
{
	ApplyClockSpeedInput(EMurimClockSpeed::Normal);
}

void AMurimPlayerController::OnActionClockSpeed2()
{
	ApplyClockSpeedInput(EMurimClockSpeed::Fast);
}

void AMurimPlayerController::OnActionClockSpeed3()
{
	ApplyClockSpeedInput(EMurimClockSpeed::Fastest);
}

void AMurimPlayerController::OnActionToggleHud()
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || !GetWorld())
	{
		return;
	}
	if (AMurimGameMode* GM = GetWorld()->GetAuthGameMode<AMurimGameMode>())
	{
		GM->ToggleHudVisibility();
	}
}

void AMurimPlayerController::OnActionSystemMenu()
{
	if (!GetWorld())
	{
		return;
	}
	if (AMurimGameMode* GM = GetWorld()->GetAuthGameMode<AMurimGameMode>())
	{
		GM->HandleEscapePressed();
	}
}
