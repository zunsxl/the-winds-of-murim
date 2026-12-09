#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MurimGameMode.generated.h"

class AMurimCameraRig;

DECLARE_MULTICAST_DELEGATE_OneParam(FOnMurimSessionStateChanged, EMurimGameSessionState);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnMurimHudVisibilityChanged, bool);
DECLARE_MULTICAST_DELEGATE(FOnMurimQuitRequested);

/**
 * Primary GameMode orchestrating Title Screen -> Start -> Live Valley -> Pause/Settings -> Return to Title -> Quit.
 */
UCLASS()
class MURIMGAME_API AMurimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AMurimGameMode();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void PostLogin(APlayerController* NewPlayer) override;

	void StartNewSession();
	void ReturnToTitle();
	void OpenPauseMenu();
	void ClosePauseMenu();
	void OpenSettingsModal(EMurimModalCaller Caller);
	void CloseSettingsModal();
	void HandleEscapePressed();

	void SetHudHidden(bool bInHidden);
	void ToggleHudVisibility();
	void RequestQuit();

	EMurimGameSessionState GetSessionState() const { return SessionState; }
	EMurimModalCaller GetSettingsCaller() const { return SettingsCaller; }
	bool IsHudHidden() const { return bHudHidden; }
	bool WasQuitRequested() const { return bQuitRequested; }
	AMurimCameraRig* GetCameraRig() const { return CachedCameraRig.Get(); }

	FOnMurimSessionStateChanged& OnSessionStateChanged() { return SessionStateChangedDelegate; }
	FOnMurimHudVisibilityChanged& OnHudVisibilityChanged() { return HudVisibilityChangedDelegate; }
	FOnMurimQuitRequested& OnQuitRequested() { return QuitRequestedDelegate; }

private:
	AMurimCameraRig* EnsureCameraRig();
	void TransitionSessionState(EMurimGameSessionState NewState);

	TWeakObjectPtr<AMurimCameraRig> CachedCameraRig;
	EMurimGameSessionState SessionState = EMurimGameSessionState::TitleScreen;
	EMurimModalCaller SettingsCaller = EMurimModalCaller::None;
	bool bHudHidden = false;
	bool bQuitRequested = false;

	FOnMurimSessionStateChanged SessionStateChangedDelegate;
	FOnMurimHudVisibilityChanged HudVisibilityChangedDelegate;
	FOnMurimQuitRequested QuitRequestedDelegate;
};
