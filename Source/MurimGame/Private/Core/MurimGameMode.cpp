#include "Core/MurimGameMode.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimCameraRig.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GenericPlatform/GenericPlatformMisc.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Settings/MurimUserSettings.h"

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
}

void AMurimGameMode::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	CachedCameraRig.Reset();
	Super::EndPlay(EndPlayReason);
}

void AMurimGameMode::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);

	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(NewPlayer))
	{
		PC->SetCameraRig(EnsureCameraRig());
		PC->SetInputModeState(SessionState);
	}
}

AMurimCameraRig* AMurimGameMode::EnsureCameraRig()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return nullptr;
	}
	if (!CachedCameraRig.IsValid())
	{
		for (TActorIterator<AMurimCameraRig> It(World); It; ++It)
		{
			CachedCameraRig = *It;
			break;
		}
		if (!CachedCameraRig.IsValid())
		{
			FActorSpawnParameters SpawnParams;
			SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			CachedCameraRig = World->SpawnActor<AMurimCameraRig>(AMurimCameraRig::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, SpawnParams);
		}
	}
	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
	{
		PC->SetCameraRig(CachedCameraRig.Get());
	}
	return CachedCameraRig.Get();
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
}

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
		static const FMurimCameraBookmark CuratedBookmarks[4] = {
			{-15000.0, 0.0, 0.0, 9500.0, 0.0, true},
			{-38000.0, 24500.0, 135.0, 3800.0, 0.0, true},
			{34000.0, -22000.0, 235.0, 8200.0, 0.0, true},
			{-20000.0, 16000.0, 162.0, 22000.0, 12.0, true}
		};
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(It->Get()))
			{
				PC->SeedDefaultBookmarks(CuratedBookmarks);
			}
		}
	}
	if (AMurimCameraRig* Rig = EnsureCameraRig())
	{
		Rig->SnapToHome();
	}
	TransitionSessionState(EMurimGameSessionState::LiveValley);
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
	}
	if (AMurimCameraRig* Rig = EnsureCameraRig())
	{
		Rig->SetTitleOrbitMode(true, 0.0);
	}
	TransitionSessionState(EMurimGameSessionState::TitleScreen);
}

void AMurimGameMode::OpenPauseMenu()
{
	if (SessionState != EMurimGameSessionState::LiveValley)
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
	TransitionSessionState(EMurimGameSessionState::PauseMenu);
}

void AMurimGameMode::ClosePauseMenu()
{
	if (SessionState != EMurimGameSessionState::PauseMenu)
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
	TransitionSessionState(EMurimGameSessionState::LiveValley);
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
		case EMurimGameSessionState::LiveValley:
			OpenPauseMenu();
			break;
		case EMurimGameSessionState::PauseMenu:
			ClosePauseMenu();
			break;
		case EMurimGameSessionState::SettingsModal:
			CloseSettingsModal();
			break;
		case EMurimGameSessionState::TitleScreen:
		default:
			break;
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
	if (SessionState == EMurimGameSessionState::LiveValley)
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
