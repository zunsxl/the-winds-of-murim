#pragma once

#include "Containers/Ticker.h"
#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "MurimGameMode.generated.h"

class AMurimGhostCamera;
class AMurimHeroCharacter;
class UMurimTitleScreenWidget;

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

	/** Chooses the hero or the free camera. Before a session starts this overrides the choice made for the map. */
	void SetPlayMode(EMurimPlayMode NewMode);
	void TogglePlayMode();
	EMurimPlayMode GetPlayMode() const { return PlayMode; }
	/** What a map starts with when nobody asked for a mode. */
	static EMurimPlayMode GetPlayModeForMap(const FString& MapPackage);
	AMurimHeroCharacter* GetHero() const { return CachedHero.Get(); }
	/** True while the hero is what the player controls. False on the title screen. */
	bool IsHeroActive() const;
	void ReturnHeroToStart();
	/** The view in use: hero, free camera or title drift. False before any camera exists. */
	bool GetViewPose(FMurimViewPose& OutPose) const;

	FOnMurimSessionStateChanged& OnSessionStateChanged() { return SessionStateChangedDelegate; }
	FOnMurimHudVisibilityChanged& OnHudVisibilityChanged() { return HudVisibilityChangedDelegate; }
	FOnMurimQuitRequested& OnQuitRequested() { return QuitRequestedDelegate; }
	FOnMurimPassTimeFadeRequested& OnPassTimeFadeRequested() { return PassTimeFadeRequestedDelegate; }

private:
	/**
	 * Keeps a loading cover up until the pipelines the city needs to draw are compiled. The engine leaves a mesh out
	 * until its pipelines exist, so on a first launch the player would otherwise see the city appear in pieces.
	 */
	void BeginPipelineHold();
	bool ContinuePipelineHold(float DeltaSeconds);
	void WaitForPipelines() const;
	bool IsPipelineHoldOver() const;
	AMurimGhostCamera* EnsureGhostCamera();
	AMurimHeroCharacter* EnsureHero();
	EMurimPlayMode ChoosePlayMode() const;
	/** Points the player's view, body and keys at whoever they control now. */
	void ApplyPlayMode();
	void OpenPausedModal(EMurimGameSessionState ModalState);
	void ClosePausedModal(EMurimGameSessionState ExpectedState);
	void TransitionSessionState(EMurimGameSessionState NewState);

	/** A slow machine still reaches the title. The rest compiles behind it. */
	static constexpr double MaxPipelineHoldSec = 60.0;
	/** Frames drawn behind the cover. Meshes join the scene in them and ask for the last pipelines. */
	static constexpr int32 CoveredWarmupFrames = 12;

	TWeakObjectPtr<UMurimTitleScreenWidget> CoveredTitle;
	double PipelineHoldStartSec = 0.0;
	int32 CoveredFrames = 0;
	FTSTicker::FDelegateHandle PipelineHoldTicker;
	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	TWeakObjectPtr<AMurimHeroCharacter> CachedHero;
	bool bHeroPlaced = false; // She is loaded behind the launch cover, before any session has put her anywhere
	TOptional<EMurimPlayMode> RequestedPlayMode;
	EMurimPlayMode PlayMode = EMurimPlayMode::Inspection;
	EMurimGameSessionState SessionState = EMurimGameSessionState::TitleScreen;
	EMurimModalCaller SettingsCaller = EMurimModalCaller::None;
	bool bHudHidden = false;
	bool bQuitRequested = false;

	FOnMurimSessionStateChanged SessionStateChangedDelegate;
	FOnMurimHudVisibilityChanged HudVisibilityChangedDelegate;
	FOnMurimQuitRequested QuitRequestedDelegate;
	FOnMurimPassTimeFadeRequested PassTimeFadeRequestedDelegate;
};
