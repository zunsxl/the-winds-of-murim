#include "Core/MurimGameMode.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimGhostCamera.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimConstants.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericPlatformMisc.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "PipelineStateCache.h"
#include "Settings/MurimUserSettings.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUISubsystem.h"
#include "World/MurimDoorRegistrySubsystem.h"

AMurimGameMode::AMurimGameMode()
{
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AMurimPlayerController::StaticClass();
}

void AMurimGameMode::BeginPlay()
{
	Super::BeginPlay();

	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->ValidateAndApplyOnLaunch();
	}

	ReturnToTitle();
	BeginPipelineHold();
}

void AMurimGameMode::BeginPipelineHold()
{
	const UWorld* World = GetWorld();
	const UMurimUISubsystem* UI = World ? World->GetSubsystem<UMurimUISubsystem>() : nullptr;
	UMurimTitleScreenWidget* Title = UI ? UI->GetTitleScreenWidget() : nullptr;
	if (!Title || !FApp::CanEverRender() || !FSlateApplication::IsInitialized() ||
	    !PipelineStateCache::IsPSOPrecachingEnabled())
	{
		return;
	}
	CoveredTitle = Title;
	CoveredFrames = 0;
	PipelineHoldStartSec = FPlatformTime::Seconds();
	Title->SetLoadingCover(true);
	// The ticker first runs once a frame is up, so the cover is on screen before the wait starts.
	PipelineHoldTicker = FTSTicker::GetCoreTicker().AddTicker(
	    FTickerDelegate::CreateUObject(this, &AMurimGameMode::ContinuePipelineHold));
}

bool AMurimGameMode::IsPipelineHoldOver() const
{
	return IsEngineExitRequested() || FPlatformTime::Seconds() - PipelineHoldStartSec >= MaxPipelineHoldSec;
}

void AMurimGameMode::WaitForPipelines() const
{
	// No scene is drawn in here, so the compiler gets the machine. The window keeps drawing the cover and answering
	// Windows. r.PSOPrecaching.MinPriorityForActivePrecacheRequests limits the count to what drawing waits for.
	while (PipelineStateCache::NumActivePrecacheRequests() > 0 && !IsPipelineHoldOver())
	{
		FSlateApplication::Get().PumpMessages();
		FSlateApplication::Get().Tick();
		FPlatformProcess::Sleep(0.03f);
	}
}

bool AMurimGameMode::ContinuePipelineHold(float DeltaSeconds)
{
	WaitForPipelines();
	if (++CoveredFrames < CoveredWarmupFrames)
	{
		return true;
	}
	if (UMurimTitleScreenWidget* Title = CoveredTitle.Get())
	{
		Title->SetLoadingCover(false);
	}
	PipelineHoldTicker.Reset();
	UE_LOG(LogMurimGame, Display, TEXT("Launch cover lifted after %.1f s with %u pipelines still to compile"),
	       FPlatformTime::Seconds() - PipelineHoldStartSec, PipelineStateCache::NumActivePrecacheRequests());
	return false;
}

void AMurimGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	FTSTicker::RemoveTicker(PipelineHoldTicker);
	PipelineHoldTicker.Reset();
	CachedGhostCamera.Reset();
	Super::EndPlay(EndPlayReason);
}

void AMurimGameMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);

	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(NewPlayer))
	{
		PC->SetGhostCamera(EnsureGhostCamera());
		PC->SetInputModeState(SessionState);
	}
}

AMurimGhostCamera* AMurimGameMode::EnsureGhostCamera()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}
	if (!CachedGhostCamera.IsValid())
	{
		for (TActorIterator<AMurimGhostCamera> It(World); It; ++It)
		{
			CachedGhostCamera = *It;
			break;
		}
		if (!CachedGhostCamera.IsValid())
		{
			FActorSpawnParameters SpawnParams;
			SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			CachedGhostCamera = World->SpawnActor<AMurimGhostCamera>(
			    AMurimGhostCamera::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		}
	}
	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
	{
		PC->SetGhostCamera(CachedGhostCamera.Get());
	}
	return CachedGhostCamera.Get();
}

namespace
{
uint64 ResolveForcedSeedOverride(const UGameInstance* GI)
{
#if !UE_BUILD_SHIPPING
	if (GI)
	{
		if (const UMurimPlaytestHookSubsystem* Hooks = GI->GetSubsystem<UMurimPlaytestHookSubsystem>())
		{
			if (Hooks->HasForcedSeed())
			{
				return Hooks->GetForcedSeed();
			}
		}
	}
#endif
	return 0;
}
} // namespace

void AMurimGameMode::StartNewSession()
{
	bQuitRequested = false;
	SettingsCaller = EMurimModalCaller::None;
	SetHudHidden(false);

	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->StartNewSession(ResolveForcedSeedOverride(GetGameInstance()));
		}
		if (UMurimDoorRegistrySubsystem* DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			DoorRegistry->ResetAllDoorsToClosed();
		}
	}

	double SavedBaseSpeed = 600.0;
	if (const UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		SavedBaseSpeed = Settings->GetCameraUserSettings().BaseFlightSpeedCmPerSec;
	}
	if (AMurimGhostCamera* GhostCamera = EnsureGhostCamera())
	{
		GhostCamera->SnapToHome(SavedBaseSpeed);
		GhostCamera->ResetCameraMotion();
	}
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::ReturnToTitle()
{
	bQuitRequested = false;
	SettingsCaller = EMurimModalCaller::None;
	SetHudHidden(false);

	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->EnterTitleScreen();
		}
		if (UMurimDoorRegistrySubsystem* DoorRegistry = World->GetSubsystem<UMurimDoorRegistrySubsystem>())
		{
			DoorRegistry->ResetAllDoorsToClosed();
		}
	}
	if (AMurimGhostCamera* GhostCamera = EnsureGhostCamera())
	{
		GhostCamera->ResetCameraMotion();
		GhostCamera->SetTitleDriftMode(true, 0.0);
	}
	TransitionSessionState(EMurimGameSessionState::TitleScreen);
}

void AMurimGameMode::OpenPausedModal(EMurimGameSessionState ModalState)
{
	if (SessionState != EMurimGameSessionState::LiveCity)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->PauseForSystemMenu();
		}
	}
	if (AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		GhostCamera->ResetCameraMotion();
	}
	TransitionSessionState(ModalState);
}

void AMurimGameMode::ClosePausedModal(EMurimGameSessionState ExpectedState)
{
	if (SessionState != ExpectedState)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->RestoreFromSystemMenu();
		}
	}
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::OpenPauseMenu()
{
	OpenPausedModal(EMurimGameSessionState::PauseMenu);
}

void AMurimGameMode::ClosePauseMenu()
{
	ClosePausedModal(EMurimGameSessionState::PauseMenu);
}

void AMurimGameMode::OpenPassTimeModal()
{
	OpenPausedModal(EMurimGameSessionState::PassTimeModal);
}

void AMurimGameMode::ClosePassTimeModal()
{
	ClosePausedModal(EMurimGameSessionState::PassTimeModal);
}

void AMurimGameMode::RequestPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (SessionState != EMurimGameSessionState::PassTimeModal)
	{
		return;
	}
	if (PassTimeFadeRequestedDelegate.IsBound())
	{
		PassTimeFadeRequestedDelegate.Broadcast(Preset, CustomHours);
	}
	else
	{
		CommitPassTimeJump(Preset, CustomHours);
	}
}

void AMurimGameMode::CommitPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours)
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TimeWeather->ExecutePassTime(Preset, CustomHours);
			if (SessionState == EMurimGameSessionState::PassTimeModal)
			{
				TimeWeather->RestoreFromSystemMenu();
			}
		}
	}
	TransitionSessionState(EMurimGameSessionState::LiveCity);
}

void AMurimGameMode::OpenSettingsModal(EMurimModalCaller Caller)
{
	if (Caller == EMurimModalCaller::None)
	{
		Caller = (SessionState == EMurimGameSessionState::TitleScreen)
		    ? EMurimModalCaller::TitleScreen
		    : EMurimModalCaller::PauseMenu;
	}
	SettingsCaller = Caller;
	TransitionSessionState(EMurimGameSessionState::SettingsModal);
}

void AMurimGameMode::CloseSettingsModal()
{
	if (SessionState != EMurimGameSessionState::SettingsModal)
	{
		return;
	}
	const EMurimGameSessionState Target = (SettingsCaller == EMurimModalCaller::TitleScreen)
	    ? EMurimGameSessionState::TitleScreen
	    : EMurimGameSessionState::PauseMenu;
	SettingsCaller = EMurimModalCaller::None;
	TransitionSessionState(Target);
}

void AMurimGameMode::HandleEscapePressed()
{
	switch (SessionState)
	{
	case EMurimGameSessionState::LiveCity:
		OpenPauseMenu();
		break;
	case EMurimGameSessionState::PauseMenu:
		ClosePauseMenu();
		break;
	case EMurimGameSessionState::PassTimeModal:
		ClosePassTimeModal();
		break;
	case EMurimGameSessionState::SettingsModal:
		CloseSettingsModal();
		break;
	case EMurimGameSessionState::TitleScreen:
	default:
		break;
	}
}

void AMurimGameMode::HandlePassTimeTogglePressed()
{
	if (SessionState == EMurimGameSessionState::LiveCity)
	{
		OpenPassTimeModal();
	}
	else if (SessionState == EMurimGameSessionState::PassTimeModal)
	{
		ClosePassTimeModal();
	}
}

void AMurimGameMode::SetHudHidden(bool bInHidden)
{
	if (bHudHidden != bInHidden)
	{
		bHudHidden = bInHidden;
		HudVisibilityChangedDelegate.Broadcast(bHudHidden);
	}
}

void AMurimGameMode::ToggleHudVisibility()
{
	if (SessionState == EMurimGameSessionState::LiveCity)
	{
		SetHudHidden(!bHudHidden);
	}
}

void AMurimGameMode::RequestQuit()
{
	bQuitRequested = true;
	QuitRequestedDelegate.Broadcast();

	if (GIsAutomationTesting)
	{
		return;
	}

	UWorld* World = GetWorld();
	APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
	if (World && PC)
	{
		UKismetSystemLibrary::QuitGame(World, PC, EQuitPreference::Quit, false);
	}
	else
	{
		FPlatformMisc::RequestExit(false);
	}
}

void AMurimGameMode::TransitionSessionState(EMurimGameSessionState NewState)
{
	SessionState = NewState;
	if (UWorld* World = GetWorld())
	{
		if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
		{
			PC->SetInputModeState(NewState);
		}
	}
	SessionStateChangedDelegate.Broadcast(NewState);
}
