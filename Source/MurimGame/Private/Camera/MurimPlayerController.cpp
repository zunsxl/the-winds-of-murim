#include "Camera/MurimPlayerController.h"
#include "Camera/MurimGhostCamera.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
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
#include "Settings/MurimUserSettings.h"
#include "UnrealClient.h"
#include "Widgets/SWindow.h"
#include "World/MurimDoorActor.h"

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

	CreateProgrammaticInputAssets();
	if (!PlayerInput)
	{
		InitInputSystem();
	}

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		LastAppliedBaseFlightSpeedCmPerSec = Settings->GetBaseFlightSpeedCmPerSec();
		SettingsChangedHandle = Settings->OnSettingsChanged().AddUObject(
		    this, &AMurimPlayerController::HandleUserSettingsChanged);
	}

	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			if (AMurimGhostCamera* GhostCamera = GM->GetGhostCamera())
			{
				SetGhostCamera(GhostCamera);
			}
			SessionState = GM->GetSessionState();
		}
	}

	SetInputModeState(SessionState);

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

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->OnSettingsChanged().Remove(SettingsChangedHandle);
	}
	SettingsChangedHandle.Reset();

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

	LiveCityMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_LiveCity"));
	ModalUiMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_ModalUI"));
	RegisteredActions.Reset();

	IaMovePlanar = MakeAction(this, TEXT("IA_MovePlanar"), EInputActionValueType::Axis2D, RegisteredActions);
	IaMoveVertical = MakeAction(this, TEXT("IA_MoveVertical"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraLook = MakeAction(this, TEXT("IA_CameraLook"), EInputActionValueType::Axis2D, RegisteredActions);
	IaSprintShift = MakeAction(this, TEXT("IA_SprintShift"), EInputActionValueType::Boolean, RegisteredActions);
	IaPrecisionAlt = MakeAction(this, TEXT("IA_PrecisionAlt"), EInputActionValueType::Boolean, RegisteredActions);
	IaWheelSpeed = MakeAction(this, TEXT("IA_WheelSpeed"), EInputActionValueType::Axis1D, RegisteredActions);
	IaInteractDoor = MakeAction(this, TEXT("IA_InteractDoor"), EInputActionValueType::Boolean, RegisteredActions);
	IaReturnHome = MakeAction(this, TEXT("IA_ReturnHome"), EInputActionValueType::Boolean, RegisteredActions);
	IaPassTime = MakeAction(this, TEXT("IA_PassTime"), EInputActionValueType::Boolean, RegisteredActions);
	IaToggleHud = MakeAction(this, TEXT("IA_ToggleHud"), EInputActionValueType::Boolean, RegisteredActions);
	IaSystemMenu = MakeAction(this, TEXT("IA_SystemMenu"), EInputActionValueType::Boolean, RegisteredActions);
	IaModalConsume = MakeAction(this, TEXT("IA_ModalConsume"), EInputActionValueType::Boolean, RegisteredActions);

	BuildLiveCityMappings();
	BuildModalUiMappings();
}

void AMurimPlayerController::BuildLiveCityMappings()
{
	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMovePlanar, EKeys::W, true, false);
	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMovePlanar, EKeys::S, true, true);
	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMovePlanar, EKeys::D, false, false);
	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMovePlanar, EKeys::A, false, true);

	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMoveVertical, EKeys::SpaceBar, false, false);
	MapKeyWithSwizzleNegate(LiveCityMappingContext, IaMoveVertical, EKeys::C, false, true);

	LiveCityMappingContext->MapKey(IaCameraLook, EKeys::Mouse2D);

	LiveCityMappingContext->MapKey(IaSprintShift, EKeys::LeftShift);
	LiveCityMappingContext->MapKey(IaSprintShift, EKeys::RightShift);
	LiveCityMappingContext->MapKey(IaPrecisionAlt, EKeys::LeftAlt);
	LiveCityMappingContext->MapKey(IaPrecisionAlt, EKeys::RightAlt);
	LiveCityMappingContext->MapKey(IaWheelSpeed, EKeys::MouseWheelAxis);

	LiveCityMappingContext->MapKey(IaInteractDoor, EKeys::E);
	LiveCityMappingContext->MapKey(IaReturnHome, EKeys::Home);
	LiveCityMappingContext->MapKey(IaPassTime, EKeys::T);
	LiveCityMappingContext->MapKey(IaToggleHud, EKeys::F10);
	LiveCityMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
}

void AMurimPlayerController::BuildModalUiMappings()
{
	ModalUiMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
	ModalUiMappingContext->MapKey(IaPassTime, EKeys::T);

	static const FKey ConsumedKeys[] = {
	    EKeys::W,
	    EKeys::A,
	    EKeys::S,
	    EKeys::D,
	    EKeys::SpaceBar,
	    EKeys::C,
	    EKeys::LeftShift,
	    EKeys::RightShift,
	    EKeys::LeftAlt,
	    EKeys::RightAlt,
	    EKeys::Mouse2D,
	    EKeys::MouseWheelAxis,
	    EKeys::E,
	    EKeys::Home,
	    EKeys::F10,
	};
	for (const FKey& Key : ConsumedKeys)
	{
		ModalUiMappingContext->MapKey(IaModalConsume, Key);
	}
}

void AMurimPlayerController::BindEnhancedInputActions()
{
	UEnhancedInputComponent* EnhancedComp = Cast<UEnhancedInputComponent>(InputComponent);
	if (!EnhancedComp)
	{
		return;
	}

	EnhancedComp->BindAction(IaMovePlanar, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionMovePlanar);
	EnhancedComp->BindAction(IaMovePlanar, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionMovePlanar);
	EnhancedComp->BindAction(IaMoveVertical, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionMoveVertical);
	EnhancedComp->BindAction(IaMoveVertical, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionMoveVertical);
	EnhancedComp->BindAction(IaCameraLook, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionCameraLook);
	EnhancedComp->BindAction(IaSprintShift, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaSprintShift, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaPrecisionAlt, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionAlt);
	EnhancedComp->BindAction(IaPrecisionAlt, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionAlt);
	EnhancedComp->BindAction(IaWheelSpeed, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionWheelSpeed);
	EnhancedComp->BindAction(IaInteractDoor, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionInteractDoor);
	EnhancedComp->BindAction(IaReturnHome, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionReturnHome);
	EnhancedComp->BindAction(IaPassTime, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionPassTime);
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

	InputSubsystem->RemoveMappingContext(LiveCityMappingContext);
	InputSubsystem->RemoveMappingContext(ModalUiMappingContext);
	InputSubsystem->AddMappingContext(LiveCityMappingContext, MurimInputConstants::LiveCityPriority);
	if (SessionState != EMurimGameSessionState::LiveCity)
	{
		InputSubsystem->AddMappingContext(ModalUiMappingContext, MurimInputConstants::ModalUiPriority);
	}
}

void AMurimPlayerController::SetGhostCamera(AMurimGhostCamera* InGhostCamera)
{
	CachedGhostCamera = InGhostCamera;
	if (InGhostCamera)
	{
		SetViewTarget(InGhostCamera);
	}
}

void AMurimPlayerController::SetInputModeState(EMurimGameSessionState NewState)
{
	SessionState = NewState;
	const bool bLive = (SessionState == EMurimGameSessionState::LiveCity);
	if (!bLive)
	{
		ClearHeldInputs();
	}

	SetShowMouseCursor(!bLive);
	if (GetLocalPlayer())
	{
		if (bLive)
		{
			FInputModeGameOnly GameOnly;
			SetInputMode(GameOnly);
		}
		else
		{
			FInputModeGameAndUI GameAndUi;
			GameAndUi.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			GameAndUi.SetHideCursorDuringCapture(false);
			SetInputMode(GameAndUi);
		}
	}

	RefreshInputMappingPriority();
}

void AMurimPlayerController::ClearHeldInputs()
{
	HeldForwardAxis = 0;
	HeldRightAxis = 0;
	HeldUpAxis = 0;
	bShiftHeld = false;
	bAltHeld = false;
	PendingMouseDeltaXCounts = 0.0;
	PendingMouseDeltaYCounts = 0.0;
	PendingWheelSteps = 0.0;
	if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		GhostCamera->ResetCameraMotion();
	}
}

void AMurimPlayerController::HandleUserSettingsChanged()
{
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	const double NewBaseSpeed = Settings->GetBaseFlightSpeedCmPerSec();
	if (!FMath::IsNearlyEqual(NewBaseSpeed, LastAppliedBaseFlightSpeedCmPerSec, 0.1))
	{
		LastAppliedBaseFlightSpeedCmPerSec = NewBaseSpeed;
		if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
		{
			if (!GhostCamera->IsTitleDriftMode())
			{
				const FMurimGhostCameraPose PrevPose = GhostCamera->GetPose();
				GhostCamera->SnapToHome(NewBaseSpeed);
				// Restore current camera pose while applying updated base speed immediately (AC-011).
#if !UE_BUILD_SHIPPING
				GhostCamera->SetCameraPoseForPlaytest(
				    PrevPose.PositionCm.X, PrevPose.PositionCm.Y, PrevPose.PositionCm.Z,
				    PrevPose.YawDeg, PrevPose.PitchDeg);
#endif
			}
		}
	}
}

void AMurimPlayerController::SimulateApplicationFocusChanged(bool bIsFocused)
{
	HandleApplicationActivationChanged(bIsFocused);
}

void AMurimPlayerController::InjectSyntheticKeyAxis(int32 Forward, int32 Right, int32 Up, bool bShift, bool bAlt)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	HeldForwardAxis = FMath::Clamp(Forward, -1, 1);
	HeldRightAxis = FMath::Clamp(Right, -1, 1);
	HeldUpAxis = FMath::Clamp(Up, -1, 1);
	bShiftHeld = bShift;
	bAltHeld = bAlt;
}

void AMurimPlayerController::InjectSyntheticMouseLook(const FVector2D& RawCounts)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	PendingMouseDeltaXCounts += RawCounts.X;
	PendingMouseDeltaYCounts += RawCounts.Y;
}

void AMurimPlayerController::InjectSyntheticWheelSteps(float Steps)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	PendingWheelSteps += Steps;
}

bool AMurimPlayerController::TriggerInteractDoor()
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return false;
	}
	AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get();
	if (!GhostCamera)
	{
		return false;
	}
	if (AMurimDoorActor* Door = GhostCamera->GetTargetDoorActor())
	{
		Door->ToggleDoor(GhostCamera);
		return true;
	}
	return false;
}

void AMurimPlayerController::TriggerReturnHome()
{
	OnActionReturnHome();
}

void AMurimPlayerController::PlayerTick(float DeltaTime)
{
	if (PlayerInput)
	{
		Super::PlayerTick(DeltaTime);
	}

	AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get();
	if (!GhostCamera)
	{
		return;
	}

	if (SessionState == EMurimGameSessionState::TitleScreen)
	{
		GhostCamera->StepCamera(DeltaTime, FMurimGhostCameraInput{});
		return;
	}

	const bool bPausedSim = (SessionState != EMurimGameSessionState::LiveCity || !bWindowFocused);
	FMurimGhostCameraInput CamInput;
	CamInput.bPaused = bPausedSim;

	if (!bPausedSim)
	{
		CamInput.ForwardAxis = HeldForwardAxis;
		CamInput.RightAxis = HeldRightAxis;
		CamInput.UpAxis = HeldUpAxis;
		CamInput.bShiftHeld = bShiftHeld;
		CamInput.bAltHeld = bAltHeld;
		CamInput.MouseDeltaXCounts = PendingMouseDeltaXCounts;
		CamInput.MouseDeltaYCounts = PendingMouseDeltaYCounts;
		CamInput.WheelSteps = PendingWheelSteps;

		if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
		{
			CamInput.MouseSensitivity = Settings->GetMouseLookSensitivity();
			CamInput.bInvertLookY = Settings->IsInvertLookYEnabled();
			CamInput.SavedBaseFlightSpeedCmPerSec = Settings->GetBaseFlightSpeedCmPerSec();
		}
	}

	PendingMouseDeltaXCounts = 0.0;
	PendingMouseDeltaYCounts = 0.0;
	PendingWheelSteps = 0.0;

	GhostCamera->StepCamera(DeltaTime, CamInput);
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

void AMurimPlayerController::OnActionMovePlanar(const FInputActionValue& Value)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	HeldRightAxis = QuantizeSignedAxis(Axis.X);
	HeldForwardAxis = QuantizeSignedAxis(Axis.Y);
}

void AMurimPlayerController::OnActionMoveVertical(const FInputActionValue& Value)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	HeldUpAxis = QuantizeSignedAxis(Value.Get<float>());
}

void AMurimPlayerController::OnActionCameraLook(const FInputActionValue& Value)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	PendingMouseDeltaXCounts += Axis.X;
	// UE5 Mouse2D +Y moves upward; convert to raw screen down-positive counts expected by FMurimGhostCameraModel.
	PendingMouseDeltaYCounts += -Axis.Y;
}

void AMurimPlayerController::OnActionShift(const FInputActionValue& Value)
{
	bShiftHeld = IsLiveCityInputEnabled() && bWindowFocused && Value.Get<bool>();
}

void AMurimPlayerController::OnActionAlt(const FInputActionValue& Value)
{
	bAltHeld = IsLiveCityInputEnabled() && bWindowFocused && Value.Get<bool>();
}

void AMurimPlayerController::OnActionWheelSpeed(const FInputActionValue& Value)
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	PendingWheelSteps += Value.Get<float>();
}

void AMurimPlayerController::OnActionInteractDoor()
{
	TriggerInteractDoor();
}

void AMurimPlayerController::OnActionReturnHome()
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		GhostCamera->RequestHomeTransition();
	}
}

void AMurimPlayerController::OnActionPassTime()
{
	if (!bWindowFocused)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->HandlePassTimeTogglePressed();
		}
	}
}

void AMurimPlayerController::OnActionToggleHud()
{
	if (!IsLiveCityInputEnabled() || !bWindowFocused)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->ToggleHudVisibility();
		}
	}
}

void AMurimPlayerController::OnActionSystemMenu()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->HandleEscapePressed();
		}
	}
}
