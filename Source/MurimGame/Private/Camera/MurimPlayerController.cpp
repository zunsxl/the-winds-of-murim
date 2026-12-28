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
#include "Hero/MurimHeroCameraComponent.h"
#include "Hero/MurimHeroCharacter.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "MurimCoreMath.h"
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
		SettingsChangedHandle =
		    Settings->OnSettingsChanged().AddUObject(this, &AMurimPlayerController::HandleUserSettingsChanged);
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
		    this, &AMurimPlayerController::HandleOsApplicationActivationChanged);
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
	HeroMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Hero"));
	ModalUiMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_ModalUI"));
	RegisteredActions.Reset();

	IaMovePlanar = MakeAction(this, TEXT("IA_MovePlanar"), EInputActionValueType::Axis2D, RegisteredActions);
	IaMoveVertical = MakeAction(this, TEXT("IA_MoveVertical"), EInputActionValueType::Axis1D, RegisteredActions);
	IaCameraLook = MakeAction(this, TEXT("IA_CameraLook"), EInputActionValueType::Axis2D, RegisteredActions);
	IaSprintShift = MakeAction(this, TEXT("IA_SprintShift"), EInputActionValueType::Boolean, RegisteredActions);
	IaPrecisionAlt = MakeAction(this, TEXT("IA_PrecisionAlt"), EInputActionValueType::Boolean, RegisteredActions);
	IaWheelSpeed = MakeAction(this, TEXT("IA_WheelSpeed"), EInputActionValueType::Axis1D, RegisteredActions);
	IaWalkToggle = MakeAction(this, TEXT("IA_WalkToggle"), EInputActionValueType::Boolean, RegisteredActions);
	IaJump = MakeAction(this, TEXT("IA_Jump"), EInputActionValueType::Boolean, RegisteredActions);
	IaShoulderSwap = MakeAction(this, TEXT("IA_ShoulderSwap"), EInputActionValueType::Boolean, RegisteredActions);
	IaTogglePlayMode = MakeAction(this, TEXT("IA_TogglePlayMode"), EInputActionValueType::Boolean, RegisteredActions);
	IaInteractDoor = MakeAction(this, TEXT("IA_InteractDoor"), EInputActionValueType::Boolean, RegisteredActions);
	IaReturnHome = MakeAction(this, TEXT("IA_ReturnHome"), EInputActionValueType::Boolean, RegisteredActions);
	IaPassTime = MakeAction(this, TEXT("IA_PassTime"), EInputActionValueType::Boolean, RegisteredActions);
	IaToggleHud = MakeAction(this, TEXT("IA_ToggleHud"), EInputActionValueType::Boolean, RegisteredActions);
	IaSystemMenu = MakeAction(this, TEXT("IA_SystemMenu"), EInputActionValueType::Boolean, RegisteredActions);
	IaModalConsume = MakeAction(this, TEXT("IA_ModalConsume"), EInputActionValueType::Axis2D, RegisteredActions);

	BuildLiveCityMappings();
	BuildHeroMappings();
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

void AMurimPlayerController::BuildHeroMappings()
{
	MapKeyWithSwizzleNegate(HeroMappingContext, IaMovePlanar, EKeys::W, true, false);
	MapKeyWithSwizzleNegate(HeroMappingContext, IaMovePlanar, EKeys::S, true, true);
	MapKeyWithSwizzleNegate(HeroMappingContext, IaMovePlanar, EKeys::D, false, false);
	MapKeyWithSwizzleNegate(HeroMappingContext, IaMovePlanar, EKeys::A, false, true);
	HeroMappingContext->MapKey(IaCameraLook, EKeys::Mouse2D);
	HeroMappingContext->MapKey(IaSprintShift, EKeys::LeftShift);
	HeroMappingContext->MapKey(IaSprintShift, EKeys::RightShift);
	HeroMappingContext->MapKey(IaWalkToggle, EKeys::LeftAlt);
	HeroMappingContext->MapKey(IaWalkToggle, EKeys::RightAlt);
	HeroMappingContext->MapKey(IaJump, EKeys::SpaceBar);
	HeroMappingContext->MapKey(IaShoulderSwap, EKeys::Q);
	HeroMappingContext->MapKey(IaInteractDoor, EKeys::E);
	HeroMappingContext->MapKey(IaReturnHome, EKeys::Home);
	HeroMappingContext->MapKey(IaPassTime, EKeys::T);
	HeroMappingContext->MapKey(IaToggleHud, EKeys::F10);
	HeroMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
#if !UE_BUILD_SHIPPING
	HeroMappingContext->MapKey(IaTogglePlayMode, EKeys::F9);
	LiveCityMappingContext->MapKey(IaTogglePlayMode, EKeys::F9);
#endif
}

void AMurimPlayerController::BuildModalUiMappings()
{
	ModalUiMappingContext->MapKey(IaSystemMenu, EKeys::Escape);
	ModalUiMappingContext->MapKey(IaPassTime, EKeys::T);

	static const FKey ConsumedKeys[] = {
	    EKeys::W,         EKeys::A,          EKeys::S,       EKeys::D,        EKeys::SpaceBar, EKeys::C,
	    EKeys::LeftShift, EKeys::RightShift, EKeys::LeftAlt, EKeys::RightAlt, EKeys::Mouse2D,  EKeys::MouseWheelAxis,
	    EKeys::E,         EKeys::Home,       EKeys::F10,     EKeys::Q,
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
	EnhancedComp->BindAction(IaMoveVertical, ETriggerEvent::Triggered, this,
	                         &AMurimPlayerController::OnActionMoveVertical);
	EnhancedComp->BindAction(IaMoveVertical, ETriggerEvent::Completed, this,
	                         &AMurimPlayerController::OnActionMoveVertical);
	EnhancedComp->BindAction(IaCameraLook, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionCameraLook);
	EnhancedComp->BindAction(IaSprintShift, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaSprintShift, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionShift);
	EnhancedComp->BindAction(IaPrecisionAlt, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionAlt);
	EnhancedComp->BindAction(IaPrecisionAlt, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionAlt);
	EnhancedComp->BindAction(IaWheelSpeed, ETriggerEvent::Triggered, this, &AMurimPlayerController::OnActionWheelSpeed);
	EnhancedComp->BindAction(IaWalkToggle, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionWalkKeyDown);
	EnhancedComp->BindAction(IaWalkToggle, ETriggerEvent::Completed, this, &AMurimPlayerController::OnActionWalkKeyUp);
	EnhancedComp->BindAction(IaJump, ETriggerEvent::Started, this, &AMurimPlayerController::OnActionJump);
	EnhancedComp->BindAction(IaShoulderSwap, ETriggerEvent::Started, this,
	                         &AMurimPlayerController::OnActionShoulderSwap);
	EnhancedComp->BindAction(IaTogglePlayMode, ETriggerEvent::Started, this,
	                         &AMurimPlayerController::OnActionTogglePlayMode);
	EnhancedComp->BindAction(IaInteractDoor, ETriggerEvent::Started, this,
	                         &AMurimPlayerController::OnActionInteractDoor);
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
	InputSubsystem->RemoveMappingContext(HeroMappingContext);
	InputSubsystem->RemoveMappingContext(ModalUiMappingContext);
	InputSubsystem->AddMappingContext(ControlledHero.IsValid() ? HeroMappingContext : LiveCityMappingContext,
	                                  MurimInputConstants::LiveCityPriority);
	if (SessionState != EMurimGameSessionState::LiveCity)
	{
		InputSubsystem->AddMappingContext(ModalUiMappingContext, MurimInputConstants::ModalUiPriority);
	}
}

void AMurimPlayerController::SetGhostCamera(AMurimGhostCamera* InGhostCamera)
{
	CachedGhostCamera = InGhostCamera;
	if (InGhostCamera && !ControlledHero.IsValid())
	{
		SetViewTarget(InGhostCamera);
	}
}

void AMurimPlayerController::SetControlledHero(AMurimHeroCharacter* InHero)
{
	if (ControlledHero.Get() == InHero)
	{
		return;
	}
	ClearHeldInputs();
	bSprintToggled = bHeroWasMoving = false;
	ControlledHero = InHero;
	if (InHero)
	{
		Possess(InHero);
		SetViewTarget(InHero);
	}
	else
	{
		UnPossess();
		if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
		{
			SetViewTarget(GhostCamera);
		}
	}
	RefreshInputMappingPriority();
}

void AMurimPlayerController::SetInputModeState(EMurimGameSessionState NewState)
{
	SessionState = NewState;
	const bool bLive = (SessionState == EMurimGameSessionState::LiveCity);
	if (!bLive)
	{
		ClearHeldInputs();
	}
	if (SessionState == EMurimGameSessionState::TitleScreen)
	{
		bWalkToggled = bSprintToggled = false; // A new session starts at a jog
	}

	SetShowMouseCursor(!bLive);
	if (GetLocalPlayer())
	{
		const bool bOffscreen = FSlateApplication::IsInitialized() && FSlateApplication::Get().IsRenderingOffScreen();
		if (bLive && !bOffscreen)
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
	bJumpPending = false;
	bWalkKeyDown = false;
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
				// Apply updated base speed immediately without disturbing current camera pose (AC-011).
				GhostCamera->SetActiveSessionSpeed(NewBaseSpeed);
			}
		}
	}
}

void AMurimPlayerController::SimulateApplicationFocusChanged(bool bIsFocused)
{
	HandleApplicationActivationChanged(bIsFocused);
}

bool AMurimPlayerController::ShouldIgnoreOsApplicationActivationChange(bool bIsFocused, bool bRenderingOffScreen)
{
	return !bIsFocused && bRenderingOffScreen;
}

#if !UE_BUILD_SHIPPING
void AMurimPlayerController::SimulateOsApplicationFocusChangedForTest(bool bIsFocused, bool bRenderingOffScreen)
{
	if (ShouldIgnoreOsApplicationActivationChange(bIsFocused, bRenderingOffScreen))
	{
		return;
	}
	HandleApplicationActivationChanged(bIsFocused);
}
#endif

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
	if (AMurimHeroCharacter* Hero = ControlledHero.Get())
	{
		return Hero->InteractWithDoor();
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
	if (ControlledHero.IsValid())
	{
		TickHero();
		return;
	}
	TickGhostCamera(DeltaTime);
}

bool AMurimPlayerController::IsHeroInputLive() const
{
	return ControlledHero.IsValid() && IsLiveCityInputEnabled() && bWindowFocused;
}

void AMurimPlayerController::SetShiftHeld(bool bHeld)
{
	if (bHeld && !bShiftHeld)
	{
		bSprintToggled = !bSprintToggled;
	}
	bShiftHeld = bHeld;
}

bool AMurimPlayerController::WantsSprint(const AMurimHeroCharacter& Hero)
{
	// Coming to a stand ends a toggled sprint, so the next step is a jog again. Changing keys on the run does not.
	const bool bMoving =
	    HeldForwardAxis != 0 || HeldRightAxis != 0 || Hero.GetMotion().Phase != EMurimHeroPhase::Idle;
	bSprintToggled = bSprintToggled && (bMoving || !bHeroWasMoving);
	bHeroWasMoving = bMoving;
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings || !Settings->IsSprintToggleEnabled())
	{
		return bShiftHeld;
	}
	return bSprintToggled;
}

void AMurimPlayerController::TickHero()
{
	AMurimHeroCharacter* Hero = ControlledHero.Get();
	UMurimHeroCameraComponent* HeroCamera = Hero->GetHeroCamera();
	FMurimHeroIntent Intent;
	Intent.bWalk = bWalkToggled;
	if (IsHeroInputLive())
	{
		HeroCamera->AddLookCounts(PendingMouseDeltaXCounts, PendingMouseDeltaYCounts);
		if (HeldForwardAxis != 0 || HeldRightAxis != 0)
		{
			// Keys are relative to the view, with this frame's look input already in it.
			const double YawDeg = HeroCamera->GetInputYawDeg();
			const double Cos = MurimCoreMath::LutCosDeg(YawDeg);
			const double Sin = MurimCoreMath::LutSinDeg(YawDeg);
			Intent.MoveDir = MurimCoreMath::Normalize2D(HeldForwardAxis * Cos - HeldRightAxis * Sin,
			                                            HeldForwardAxis * Sin + HeldRightAxis * Cos);
		}
		Intent.bSprint = WantsSprint(*Hero);
		Intent.bJumpPressed = bJumpPending;
	}
	bJumpPending = false;
	PendingMouseDeltaXCounts = PendingMouseDeltaYCounts = PendingWheelSteps = 0.0;
	Hero->SetIntent(Intent);
}

void AMurimPlayerController::TickGhostCamera(float DeltaTime)
{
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

void AMurimPlayerController::HandleOsApplicationActivationChanged(bool bIsFocused)
{
	const bool bRenderingOffScreen =
	    FSlateApplication::IsInitialized() && FSlateApplication::Get().IsRenderingOffScreen();
	if (ShouldIgnoreOsApplicationActivationChange(bIsFocused, bRenderingOffScreen))
	{
		return;
	}
	HandleApplicationActivationChanged(bIsFocused);
}

void AMurimPlayerController::HandleApplicationActivationChanged(bool bIsFocused)
{
	bWindowFocused = bIsFocused;
	if (!bIsFocused)
	{
		ClearHeldInputs();
		if (UWorld* World = GetWorld())
		{
			if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>();
			    GM && GM->GetSessionState() == EMurimGameSessionState::LiveCity)
			{
				GM->OpenPauseMenu();
			}
			else if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
			{
				TimeWeather->HandleApplicationFocusLost();
			}
		}
	}
}

void AMurimPlayerController::HandleViewportResized(FViewport* InViewport, uint32 ResizeFlags)
{
	bWalkKeyDown = false; // Alt+Enter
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
	SetShiftHeld(IsLiveCityInputEnabled() && bWindowFocused && Value.Get<bool>());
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

void AMurimPlayerController::InjectHeroMove(int32 Forward, int32 Right)
{
	if (IsHeroInputLive())
	{
		HeldForwardAxis = FMath::Clamp(Forward, -1, 1);
		HeldRightAxis = FMath::Clamp(Right, -1, 1);
	}
}

void AMurimPlayerController::InjectHeroSprint(bool bHeld)
{
	SetShiftHeld(bHeld && IsHeroInputLive());
}

void AMurimPlayerController::InjectHeroWalkKey(bool bDown)
{
	if (bDown)
	{
		OnActionWalkKeyDown();
	}
	else
	{
		OnActionWalkKeyUp();
	}
}

void AMurimPlayerController::InjectHeroWalkToggle()
{
	OnActionWalkKeyDown();
	OnActionWalkKeyUp();
}

void AMurimPlayerController::InjectHeroJump()
{
	OnActionJump();
}

void AMurimPlayerController::InjectHeroShoulderSwap()
{
	OnActionShoulderSwap();
}

void AMurimPlayerController::OnActionWalkKeyDown()
{
	bWalkKeyDown = IsHeroInputLive();
}

void AMurimPlayerController::OnActionWalkKeyUp()
{
	if (bWalkKeyDown && IsHeroInputLive())
	{
		bWalkToggled = !bWalkToggled;
	}
	bWalkKeyDown = false;
}

void AMurimPlayerController::OnActionJump()
{
	bJumpPending = bJumpPending || IsHeroInputLive();
}

void AMurimPlayerController::OnActionShoulderSwap()
{
	if (IsHeroInputLive())
	{
		ControlledHero->GetHeroCamera()->RequestShoulderSwap();
	}
}

void AMurimPlayerController::OnActionTogglePlayMode()
{
#if !UE_BUILD_SHIPPING
	const UWorld* World = GetWorld();
	AMurimGameMode* GM = World ? World->GetAuthGameMode<AMurimGameMode>() : nullptr;
	if (GM && IsLiveCityInputEnabled())
	{
		GM->TogglePlayMode();
	}
#endif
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
	if (ControlledHero.IsValid())
	{
		if (AMurimGameMode* GM = GetWorld()->GetAuthGameMode<AMurimGameMode>())
		{
			GM->ReturnHeroToStart();
		}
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
