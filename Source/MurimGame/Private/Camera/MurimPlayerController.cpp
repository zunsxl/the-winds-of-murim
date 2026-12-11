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
#include "GameFramework/PlayerInput.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "MurimCoreMath.h"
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

bool IsAltDownSafe(const UPlayerInput* Input)
{
	if (Input && (Input->IsPressed(EKeys::LeftAlt) || Input->IsPressed(EKeys::RightAlt)))
	{
		return true;
	}
	return FSlateApplication::IsInitialized() && FSlateApplication::Get().GetModifierKeys().IsAltDown();
}

bool IsCtrlDownSafe(const UPlayerInput* Input)
{
	if (Input && (Input->IsPressed(EKeys::LeftControl) || Input->IsPressed(EKeys::RightControl)))
	{
		return true;
	}
	return FSlateApplication::IsInitialized() && FSlateApplication::Get().GetModifierKeys().IsControlDown();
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
	if (InputComponent)
	{
		InputComponent->KeyBindings.Reset();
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
	IaCameraShiftBoost = MakeAction(this, TEXT("IA_CameraShiftBoost"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraDragPan = MakeAction(this, TEXT("IA_CameraDragPan"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraYaw = MakeAction(this, TEXT("IA_CameraYaw"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraDragRotateTilt = MakeAction(this, TEXT("IA_CameraDragRotateTilt"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraPitch = MakeAction(this, TEXT("IA_CameraPitch"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraZoom = MakeAction(this, TEXT("IA_CameraZoom"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraKeyboardZoom = MakeAction(this, TEXT("IA_CameraKeyboardZoom"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraAltOrbitZoom = MakeAction(this, TEXT("IA_CameraAltOrbitZoom"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraResetTilt = MakeAction(this, TEXT("IA_CameraResetTilt"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraYawStepLeft = MakeAction(this, TEXT("IA_CameraYawStepLeft"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraYawStepRight = MakeAction(this, TEXT("IA_CameraYawStepRight"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraFaceNorth = MakeAction(this, TEXT("IA_CameraFaceNorth"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraBookmark1 = MakeAction(this, TEXT("IA_CameraBookmark1"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraBookmark2 = MakeAction(this, TEXT("IA_CameraBookmark2"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraBookmark3 = MakeAction(this, TEXT("IA_CameraBookmark3"), EInputActionValueType::Boolean, RegisteredActions);
	IaCameraBookmark4 = MakeAction(this, TEXT("IA_CameraBookmark4"), EInputActionValueType::Boolean, RegisteredActions);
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
	LiveValleyMappingContext->MapKey(IaCameraAltOrbitZoom, EKeys::LeftMouseButton);

	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraYaw, EKeys::E, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraYaw, EKeys::Q, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPitch, EKeys::R, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraPitch, EKeys::F, false, true);
	LiveValleyMappingContext->MapKey(IaCameraZoom, EKeys::MouseWheelAxis);

	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::Equals, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::PageUp, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::Add, false, false);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::Hyphen, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::PageDown, false, true);
	MapKeyWithSwizzleNegate(LiveValleyMappingContext, IaCameraKeyboardZoom, EKeys::Subtract, false, true);

	LiveValleyMappingContext->MapKey(IaCameraResetTilt, EKeys::T);
	LiveValleyMappingContext->MapKey(IaCameraYawStepLeft, EKeys::LeftBracket);
	LiveValleyMappingContext->MapKey(IaCameraYawStepRight, EKeys::RightBracket);
	LiveValleyMappingContext->MapKey(IaCameraFaceNorth, EKeys::N);
	LiveValleyMappingContext->MapKey(IaCameraBookmark1, EKeys::F5);
	LiveValleyMappingContext->MapKey(IaCameraBookmark2, EKeys::F6);
	LiveValleyMappingContext->MapKey(IaCameraBookmark3, EKeys::F7);
	LiveValleyMappingContext->MapKey(IaCameraBookmark4, EKeys::F8);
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
	const FKey BlockedKeys[] = {
		EKeys::W, EKeys::A, EKeys::S, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right,
		EKeys::Q, EKeys::E, EKeys::R, EKeys::F, EKeys::LeftShift, EKeys::RightShift, EKeys::Home,
		EKeys::Equals, EKeys::Hyphen, EKeys::PageUp, EKeys::PageDown, EKeys::Add, EKeys::Subtract,
		EKeys::T, EKeys::LeftBracket, EKeys::RightBracket, EKeys::N, EKeys::F5, EKeys::F6, EKeys::F7, EKeys::F8,
		EKeys::SpaceBar, EKeys::One, EKeys::Two, EKeys::Three, EKeys::F10,
		EKeys::RightMouseButton, EKeys::MiddleMouseButton, EKeys::MouseWheelAxis};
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
	EnhancedComp->BindAction(IaCameraShiftBoost, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaCameraShiftBoost, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaCameraDragPan, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionDragPan);
	EnhancedComp->BindAction(IaCameraDragPan, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionDragPan);
	EnhancedComp->BindAction(IaCameraYaw, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionYaw);
	EnhancedComp->BindAction(IaCameraYaw, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionYaw);
	EnhancedComp->BindAction(IaCameraDragRotateTilt, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionDragRotateTilt);
	EnhancedComp->BindAction(IaCameraDragRotateTilt, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionDragRotateTilt);
	EnhancedComp->BindAction(IaCameraPitch, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionPitch);
	EnhancedComp->BindAction(IaCameraPitch, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionPitch);
	EnhancedComp->BindAction(IaCameraZoom, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionZoom);
	EnhancedComp->BindAction(IaCameraKeyboardZoom, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionKeyboardZoom);
	EnhancedComp->BindAction(IaCameraKeyboardZoom, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionKeyboardZoom);
	EnhancedComp->BindAction(IaCameraAltOrbitZoom, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionAltOrbitZoom);
	EnhancedComp->BindAction(IaCameraAltOrbitZoom, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionAltOrbitZoom);
	EnhancedComp->BindAction(IaCameraResetTilt, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionResetTilt);
	EnhancedComp->BindAction(IaCameraYawStepLeft, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionYawStepLeft);
	EnhancedComp->BindAction(IaCameraYawStepRight, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionYawStepRight);
	EnhancedComp->BindAction(IaCameraFaceNorth, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionFaceNorth);
	EnhancedComp->BindAction(IaCameraBookmark1, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionBookmark1);
	EnhancedComp->BindAction(IaCameraBookmark2, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionBookmark2);
	EnhancedComp->BindAction(IaCameraBookmark3, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionBookmark3);
	EnhancedComp->BindAction(IaCameraBookmark4, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionBookmark4);
	EnhancedComp->BindAction(IaCameraResetHome, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionResetHome);
	EnhancedComp->BindAction(IaClockPause, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockPause);
	EnhancedComp->BindAction(IaClockSpeed1, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed1);
	EnhancedComp->BindAction(IaClockSpeed2, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed2);
	EnhancedComp->BindAction(IaClockSpeed3, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionClockSpeed3);
	EnhancedComp->BindAction(IaToggleHud, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionToggleHud);
	EnhancedComp->BindAction(IaSystemMenu, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionSystemMenu);

	FInputKeyBinding& LmbDbl = InputComponent->BindKey(EKeys::LeftMouseButton, IE_DoubleClick, this, &AMurimPlayerController::OnDoubleClickLmb);
	LmbDbl.bConsumeInput = false;
	FInputKeyBinding& MmbDbl = InputComponent->BindKey(EKeys::MiddleMouseButton, IE_DoubleClick, this, &AMurimPlayerController::OnDoubleClickMmb);
	MmbDbl.bConsumeInput = false;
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
		bAltLmbHeld = false;
		bAltRmbHeld = false;
		bHasDragAnchorPlane = false;
		bHasPrevDragCursor = false;
		PendingWheelNotches = 0.0;
		PendingCtrlWheelPitchNotches = 0.0;
		bHasSyntheticWheelCursor = false;
		UpdateCameraDragCursorState();
	}
}

void AMurimPlayerController::ClearHeldInputs()
{
	HeldForwardAxis = 0;
	HeldRightAxis = 0;
	HeldYawAxis = 0;
	HeldPitchAxis = 0;
	HeldKeyboardZoomAxis = 0.0;
	bShiftHeld = false;
	bRmbHeld = false;
	bMmbHeld = false;
	bAltLmbHeld = false;
	bAltRmbHeld = false;
	bHasDragAnchorPlane = false;
	bHasPrevDragCursor = false;
	SyntheticDragDeltaPx = FVector2D::ZeroVector;
	PendingWheelNotches = 0.0;
	PendingCtrlWheelPitchNotches = 0.0;
	bHasSyntheticWheelCursor = false;
	if (AMurimCameraRig* Rig = CachedCameraRig.Get())
	{
		Rig->ResetCameraMotion();
	}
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

void AMurimPlayerController::InjectSyntheticMouseDrag(bool bRmb, bool bMmb, const FVector2D& DeltaPx, bool bAlt)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	bRmbHeld = bRmb && !bAlt;
	bAltRmbHeld = bRmb && bAlt;
	bMmbHeld = bMmb && !bAlt;
	bAltLmbHeld = bMmb && bAlt;
	if (!bRmbHeld)
	{
		bHasDragAnchorPlane = false;
	}
	SyntheticDragDeltaPx += DeltaPx;
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::InjectSyntheticWheelNotches(float Notches, bool bCtrl, const FVector2D* CursorScreenPx)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	if (bCtrl)
	{
		PendingCtrlWheelPitchNotches += static_cast<double>(Notches);
		return;
	}
	PendingWheelNotches += static_cast<double>(Notches);
	if (CursorScreenPx)
	{
		bHasSyntheticWheelCursor = true;
		SyntheticWheelCursorPx = *CursorScreenPx;
	}
}

void AMurimPlayerController::InjectSyntheticKeyboardZoom(float Axis, bool bShift)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	HeldKeyboardZoomAxis = static_cast<double>(FMath::Clamp(Axis, -1.0f, 1.0f));
	bShiftHeld = bShift;
}

void AMurimPlayerController::TriggerDoubleClickGroundAtScreenPos(const FVector2D& ScreenPx)
{
	AMurimCameraRig* Rig = CachedCameraRig.Get();
	if (!Rig || !IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	FVector RayOrigin = FVector::ZeroVector;
	FVector RayDir = FVector::ZeroVector;
	if (DeprojectScreenPositionToWorld(ScreenPx.X, ScreenPx.Y, RayOrigin, RayDir))
	{
		FVector HitPoint = FVector::ZeroVector;
		if (Rig->RaycastTerrainUnderRay(RayOrigin, RayDir, HitPoint))
		{
			Rig->RequestFocusGlide(static_cast<double>(HitPoint.X), static_cast<double>(HitPoint.Y));
		}
	}
}

void AMurimPlayerController::TriggerDoubleClickTiltReset()
{
	TriggerTiltReset();
}

void AMurimPlayerController::TriggerYawStep45(int32 Direction)
{
	if (IsLiveValleyInputEnabled() && bWindowFocused && CachedCameraRig.IsValid())
	{
		CachedCameraRig->RequestYawStep45(Direction);
	}
}

void AMurimPlayerController::TriggerNorthReset()
{
	if (IsLiveValleyInputEnabled() && bWindowFocused && CachedCameraRig.IsValid())
	{
		CachedCameraRig->RequestNorthReset();
	}
}

void AMurimPlayerController::TriggerTiltReset()
{
	if (IsLiveValleyInputEnabled() && bWindowFocused && CachedCameraRig.IsValid())
	{
		CachedCameraRig->RequestTiltReset();
	}
}

void AMurimPlayerController::SaveBookmark(int32 SlotIndex)
{
	const AMurimCameraRig* Rig = CachedCameraRig.Get();
	if (!Rig || !IsLiveValleyInputEnabled() || !bWindowFocused || SlotIndex < 0 || SlotIndex >= 4)
	{
		return;
	}
	const FMurimCameraPose& Pose = Rig->GetPose();
	Bookmarks[SlotIndex] = FMurimCameraBookmark{
		Pose.FocusXCm, Pose.FocusYCm, Pose.YawDeg, Pose.ArmLengthCm, Pose.PitchOffsetDeg, true};
}

void AMurimPlayerController::RecallBookmark(int32 SlotIndex)
{
	AMurimCameraRig* Rig = CachedCameraRig.Get();
	if (!Rig || !IsLiveValleyInputEnabled() || !bWindowFocused || SlotIndex < 0 || SlotIndex >= 4)
	{
		return;
	}
	if (Bookmarks[SlotIndex].bValid)
	{
		Rig->RequestBookmarkTransition(Bookmarks[SlotIndex]);
	}
}

void AMurimPlayerController::SeedDefaultBookmarks(const FMurimCameraBookmark (&InBookmarks)[4])
{
	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		Bookmarks[Idx] = InBookmarks[Idx];
	}
}

const FMurimCameraBookmark& AMurimPlayerController::GetBookmark(int32 SlotIndex) const
{
	static const FMurimCameraBookmark EmptyBookmark{};
	return (SlotIndex >= 0 && SlotIndex < 4) ? Bookmarks[SlotIndex] : EmptyBookmark;
}

void AMurimPlayerController::OnDoubleClickLmb()
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud || IsAltDownSafe(PlayerInput))
	{
		return;
	}
	double MouseX = 0.0;
	double MouseY = 0.0;
	if (GetMousePosition(MouseX, MouseY))
	{
		TriggerDoubleClickGroundAtScreenPos(FVector2D(MouseX, MouseY));
	}
}

void AMurimPlayerController::OnDoubleClickMmb()
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused || bPointerOverHud)
	{
		return;
	}
	TriggerDoubleClickTiltReset();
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
	CamIn.bRmbDragActive = bRmbHeld;
	CamIn.WheelDeltaNotches = PendingWheelNotches;
	CamIn.KeyboardZoomAxis = HeldKeyboardZoomAxis;
	CamIn.CtrlWheelPitchNotches = PendingCtrlWheelPitchNotches;
	PendingWheelNotches = 0.0;
	PendingCtrlWheelPitchNotches = 0.0;

	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		CamIn.Sensitivity = static_cast<double>(Settings->GetCameraSensitivity());
		CamIn.bZoomToCursor = Settings->IsZoomToCursorEnabled();
		CamIn.bAutoPitchOnZoom = Settings->IsAutoPitchOnZoomEnabled();
		CamIn.bInvertOrbitYaw = Settings->IsInvertOrbitYawEnabled();
		CamIn.bInvertPitchTilt = Settings->IsInvertPitchTiltEnabled();
		CamIn.Smoothing01 = static_cast<double>(Settings->GetCameraSmoothing());
		if (IsEdgePanAllowed())
		{
			ComputeEdgePanInput(CamIn.EdgePanX, CamIn.EdgePanY);
		}
	}

	GatherDragAndCursorInputs(*Rig, CamIn);
	Rig->StepCamera(DeltaTime, CamIn);
}

void AMurimPlayerController::GatherDragAndCursorInputs(const AMurimCameraRig& Rig, FMurimCameraInput& OutInput)
{
	if (OutInput.bZoomToCursor && (OutInput.WheelDeltaNotches != 0.0 || bAltRmbHeld))
	{
		PopulateCursorGroundHit(Rig, OutInput);
	}
	bHasSyntheticWheelCursor = false;

	if (!bPointerOverHud && (bRmbHeld || bMmbHeld || bAltLmbHeld || bAltRmbHeld))
	{
		if (bRmbHeld)
		{
			ComputeRmbGroundDelta(OutInput.RmbGroundHitDeltaXCm, OutInput.RmbGroundHitDeltaYCm);
		}
		if (bMmbHeld || bAltLmbHeld)
		{
			ComputeMmbDragDelta(OutInput.MmbDeltaXPx, OutInput.MmbDeltaYPx);
		}
		if (bAltRmbHeld)
		{
			double UnusedX = 0.0;
			ComputeMmbDragDelta(UnusedX, OutInput.AltRmbZoomDeltaPx);
			OutInput.AltRmbZoomDeltaPx = -OutInput.AltRmbZoomDeltaPx;
		}
		SyntheticDragDeltaPx = FVector2D::ZeroVector;
	}
}

void AMurimPlayerController::PopulateCursorGroundHit(const AMurimCameraRig& Rig, FMurimCameraInput& OutInput) const
{
	double ScreenX = 0.0;
	double ScreenY = 0.0;
	if (bHasSyntheticWheelCursor)
	{
		ScreenX = static_cast<double>(SyntheticWheelCursorPx.X);
		ScreenY = static_cast<double>(SyntheticWheelCursorPx.Y);
	}
	else if (!GetMousePosition(ScreenX, ScreenY))
	{
		return;
	}

	FVector RayOrigin = FVector::ZeroVector;
	FVector RayDir = FVector::ZeroVector;
	if (!DeprojectScreenPositionToWorld(ScreenX, ScreenY, RayOrigin, RayDir))
	{
		if (!bHasSyntheticWheelCursor)
		{
			return;
		}
		const FMurimCameraPose& Pose = Rig.GetPose();
		const FRotationMatrix RotMat(FRotator(Pose.EffectivePitchDeg, Pose.YawDeg, 0.0));
		const double NdcX = (ScreenX / 960.0) - 1.0;
		const double NdcY = (1.0 - (ScreenY / 540.0)) * (1080.0 / 1920.0);
		RayOrigin = Rig.GetEyeWorldLocation();
		RayDir = (RotMat.GetUnitAxis(EAxis::X) + RotMat.GetUnitAxis(EAxis::Y) * NdcX
			+ RotMat.GetUnitAxis(EAxis::Z) * NdcY).GetSafeNormal();
	}

	FVector HitPoint = FVector::ZeroVector;
	if (Rig.RaycastTerrainUnderRay(RayOrigin, RayDir, HitPoint))
	{
		OutInput.bHasCursorGroundHit = true;
		OutInput.CursorWorldXCm = static_cast<double>(HitPoint.X);
		OutInput.CursorWorldYCm = static_cast<double>(HitPoint.Y);
	}
}

void AMurimPlayerController::LatchRmbDragAnchor(const AMurimCameraRig& Rig, const FVector2D& ScreenPx)
{
	if (bHasDragAnchorPlane)
	{
		return;
	}
	DragAnchorPlaneZCm = Rig.GetPose().FocusZCm;
	FVector RayOrigin = FVector::ZeroVector;
	FVector RayDir = FVector::ZeroVector;
	FVector HitPoint = FVector::ZeroVector;
	if (DeprojectScreenPositionToWorld(ScreenPx.X, ScreenPx.Y, RayOrigin, RayDir) &&
	    Rig.RaycastTerrainUnderRay(RayOrigin, RayDir, HitPoint))
	{
		DragAnchorPlaneZCm = static_cast<double>(HitPoint.Z);
	}
	bHasDragAnchorPlane = true;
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
	if (!GetMousePosition(MouseX, MouseY) || MouseX < 0.0 || MouseY < 0.0 ||
	    MouseX >= static_cast<double>(ViewW) || MouseY >= static_cast<double>(ViewH))
	{
		return;
	}

	const double Band = FMath::Max(1.0, CachedCameraConfig.EdgePanTriggerBandPx);
	if (MouseX <= Band)
	{
		OutEdgeX = -MurimCoreMath::Smoothstep01((Band - MouseX) / Band);
	}
	else if (MouseX >= static_cast<double>(ViewW) - Band)
	{
		OutEdgeX = MurimCoreMath::Smoothstep01((Band - (static_cast<double>(ViewW) - MouseX)) / Band);
	}

	if (MouseY <= Band)
	{
		OutEdgeY = MurimCoreMath::Smoothstep01((Band - MouseY) / Band);
	}
	else if (MouseY >= static_cast<double>(ViewH) - Band)
	{
		OutEdgeY = -MurimCoreMath::Smoothstep01((Band - (static_cast<double>(ViewH) - MouseY)) / Band);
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
		LatchRmbDragAnchor(*Rig, PrevDragCursorPx);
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
			LatchRmbDragAnchor(*Rig, PrevDragCursorPx);
			return;
		}
		LatchRmbDragAnchor(*Rig, PrevDragCursorPx);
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
		if (Rig->RaycastGroundPlaneAtZ(PrevOrigin, PrevDir, DragAnchorPlaneZCm, PrevHit) &&
		    Rig->RaycastGroundPlaneAtZ(CurrOrigin, CurrDir, DragAnchorPlaneZCm, CurrHit))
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
	const bool bAnyDrag = bRmbHeld || bMmbHeld || bAltLmbHeld || bAltRmbHeld;
	const bool bNewDrag = IsLiveValleyInputEnabled() && bWindowFocused && !bPointerOverHud && bAnyDrag;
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
	if (!bPressed)
	{
		bRmbHeld = false;
		bAltRmbHeld = false;
		bHasDragAnchorPlane = false;
	}
	else if (IsAltDownSafe(PlayerInput))
	{
		bAltRmbHeld = true;
		bRmbHeld = false;
		bHasDragAnchorPlane = false;
	}
	else
	{
		bRmbHeld = true;
		bAltRmbHeld = false;
		bHasDragAnchorPlane = false;
	}
	if (!bRmbHeld && !bMmbHeld && !bAltLmbHeld && !bAltRmbHeld)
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
	if (!bRmbHeld && !bMmbHeld && !bAltLmbHeld && !bAltRmbHeld)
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
	const double Notches = static_cast<double>(Value.Get<float>());
	if (IsCtrlDownSafe(PlayerInput))
	{
		PendingCtrlWheelPitchNotches += Notches;
		return;
	}
	PendingWheelNotches += Notches;
}

void AMurimPlayerController::OnActionKeyboardZoom(const FInputActionValue& Value)
{
	HeldKeyboardZoomAxis = (IsLiveValleyInputEnabled() && bWindowFocused)
		? static_cast<double>(FMath::Clamp(Value.Get<float>(), -1.0f, 1.0f))
		: 0.0;
}

void AMurimPlayerController::OnActionAltOrbitZoom(const FInputActionValue& Value)
{
	const bool bPressed = Value.Get<bool>() && IsLiveValleyInputEnabled() && bWindowFocused && !bPointerOverHud &&
		IsAltDownSafe(PlayerInput);
	bAltLmbHeld = bPressed;
	if (!bRmbHeld && !bMmbHeld && !bAltLmbHeld && !bAltRmbHeld)
	{
		bHasPrevDragCursor = false;
	}
	UpdateCameraDragCursorState();
}

void AMurimPlayerController::OnActionResetTilt()
{
	TriggerTiltReset();
}

void AMurimPlayerController::OnActionYawStepLeft()
{
	TriggerYawStep45(-1);
}

void AMurimPlayerController::OnActionYawStepRight()
{
	TriggerYawStep45(1);
}

void AMurimPlayerController::OnActionFaceNorth()
{
	TriggerNorthReset();
}

void AMurimPlayerController::OnActionBookmark1()
{
	HandleBookmarkInput(0);
}

void AMurimPlayerController::OnActionBookmark2()
{
	HandleBookmarkInput(1);
}

void AMurimPlayerController::OnActionBookmark3()
{
	HandleBookmarkInput(2);
}

void AMurimPlayerController::OnActionBookmark4()
{
	HandleBookmarkInput(3);
}

void AMurimPlayerController::HandleBookmarkInput(int32 SlotIndex)
{
	if (!IsLiveValleyInputEnabled() || !bWindowFocused)
	{
		return;
	}
	if (IsCtrlDownSafe(PlayerInput))
	{
		SaveBookmark(SlotIndex);
	}
	else
	{
		RecallBookmark(SlotIndex);
	}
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
