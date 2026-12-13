#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MurimGameMode.generated.h"

class AMurimGhostCamera;

DECLARE_MULTICAST_DELEGATE_OneParam(FOnMurimSessionStateChanged, EMurimGameSessionState);
DECLARE_MULTICAST_DELEGATE_OneParam(FOnMurimHudVisibilityChanged, bool);
DECLARE_MULTICAST_DELEGATE(FOnMurimQuitRequested);
DECLARE_MULTICAST_DELEGATE_TwoParams(FOnMurimPassTimeFadeRequested, EMurimPassTimePreset, int32);

/**
 * Primary GameMode orchestrating Title Screen -> Start -> Live City -> Pause/Settings/PassTime -> Return to Title -> Quit.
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
	void OpenPassTimeModal();
	void ClosePassTimeModal();
	void RequestPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours = 1);
	void CommitPassTimeJump(EMurimPassTimePreset Preset, int32 CustomHours = 1);
	void OpenSettingsModal(EMurimModalCaller Caller);
	void CloseSettingsModal();
	void HandleEscapePressed();
	void HandlePassTimeTogglePressed();

	void SetHudHidden(bool bInHidden);
	void ToggleHudVisibility();
	void RequestQuit();

	EMurimGameSessionState GetSessionState() const { return SessionState; }
	EMurimModalCaller GetSettingsCaller() const { return SettingsCaller; }
	bool IsHudHidden() const { return bHudHidden; }
	bool WasQuitRequested() const { return bQuitRequested; }
	AMurimGhostCamera* GetGhostCamera() const { return CachedGhostCamera.Get(); }

	FOnMurimSessionStateChanged& OnSessionStateChanged() { return SessionStateChangedDelegate; }
	FOnMurimHudVisibilityChanged& OnHudVisibilityChanged() { return HudVisibilityChangedDelegate; }
	FOnMurimQuitRequested& OnQuitRequested() { return QuitRequestedDelegate; }
	FOnMurimPassTimeFadeRequested& OnPassTimeFadeRequested() { return PassTimeFadeRequestedDelegate; }

private:
	AMurimGhostCamera* EnsureGhostCamera();
	void OpenPausedModal(EMurimGameSessionState ModalState);
	void ClosePausedModal(EMurimGameSessionState ExpectedState);
	void TransitionSessionState(EMurimGameSessionState NewState);

	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	EMurimGameSessionState SessionState = EMurimGameSessionState::TitleScreen;
	EMurimModalCaller SettingsCaller = EMurimModalCaller::None;
	bool bHudHidden = false;
	bool bQuitRequested = false;

	FOnMurimSessionStateChanged SessionStateChangedDelegate;
	FOnMurimHudVisibilityChanged HudVisibilityChangedDelegate;
	FOnMurimQuitRequested QuitRequestedDelegate;
	FOnMurimPassTimeFadeRequested PassTimeFadeRequestedDelegate;
};
