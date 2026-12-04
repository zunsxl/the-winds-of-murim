#pragma once

#include "Containers/Ticker.h"
#include "CoreMinimal.h"
#include "GenericPlatform/GenericWindow.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Templates/Function.h"

#if !UE_BUILD_SHIPPING
#include "Camera/MurimCameraPawn.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "World/MurimWorldSubsystem.h"
#endif

#include "MurimShellSubsystem.generated.h"

class AMurimPlayerController;
class FNavigationConfig;
class ULevelStreamingDynamic;
class UMurimClockPanel;
class UMurimEscMenu;
class UMurimKeyReference;
class UMurimLoadingScreen;
class UMurimWorldSubsystem;
class UUserWidget;
class UWorld;

/**
 * Owns application-wide navigation suppression, borderless fullscreen setup,
 * Boot-to-HomeValley loading/reveal flow, F1/Esc panel state machine,
 * focus-loss handling, and immediate Quit / window-close (§3.9).
 */
UCLASS()
class MURIMGAME_API UMurimShellSubsystem : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    static constexpr int32 RequiredReadyFrames = 30;

    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    /** Starts the Boot loading screen and async HomeValley stream for World (§3.9.1). */
    void StartBootSequence(UWorld* World);

    /** Advances loading readiness and triggers reveal after RequiredReadyFrames (§3.9.1). */
    void TickLoading(float DeltaTime);

    /** Attaches controller/world directly for headless tests without running Boot stream. */
    void BindRevealedWorldForTest(UWorld* World);

    /** Overrides HomeValley stream readiness for headless tests without /Game/Maps/HomeValley. */
    void SetTestHomeValleyReadyOverride(bool bEnableOverride, bool bReady);

    /** Overrides exit action during Automation tests so Quit does not terminate the test runner. */
    void SetExitCallbackForTest(TFunction<void()> InCallback);

    /** Application focus and exit entry points (§3.9.2, §3.9.4). */
    void HandleApplicationWillDeactivate();
    void HandleApplicationHasReactivated();
    bool HandleSystemWindowClose();
    void RequestQuit();

    /** Panel/menu state transitions (§3.9.2, §3.9.3). */
    void HandleKeyReferenceRequested();
    void HandleMenuRequested();
    void ResumeFromMenu();

    EWindowMode::Type GetAppliedWindowMode() const
    {
        return AppliedWindowMode;
    }
    FIntPoint GetAppliedResolution() const
    {
        return AppliedResolution;
    }
    bool IsBootActive() const
    {
        return bBootActive;
    }
    bool IsValleyRevealed() const
    {
        return bValleyRevealed;
    }
    bool IsLoadingScreenVisible() const
    {
        return bLoadingVisible;
    }
    bool IsClockPanelVisible() const
    {
        return bClockPanelVisible;
    }
    bool IsKeyReferenceVisible() const
    {
        return bKeyReferenceVisible;
    }
    bool IsEscMenuVisible() const
    {
        return bEscMenuVisible;
    }
    bool WasExitRequested() const
    {
        return bExitRequested;
    }
    int32 GetReadyFramesRendered() const
    {
        return ReadyFramesRendered;
    }

    UMurimLoadingScreen* GetLoadingWidget() const
    {
        return LoadingWidget;
    }
    UMurimClockPanel* GetClockPanelWidget() const
    {
        return ClockPanelWidget;
    }
    UMurimKeyReference* GetKeyReferenceWidget() const
    {
        return KeyReferenceWidget;
    }
    UMurimEscMenu* GetEscMenuWidget() const
    {
        return EscMenuWidget;
    }

#if !UE_BUILD_SHIPPING
    /** Scripted UI click, focus, snapshot readers, and deterministic setup for automated playtests (§3.4.3). */
    bool SimulateWidgetClick(FName ButtonName);
    void SimulateWindowFocusChange(bool bFocused);
    FMurimCameraRigSnapshot GetCameraRigSnapshot() const;
    FMurimClockPanelSnapshot GetClockPanelSnapshot() const;
    FMurimKeyRefSnapshot GetKeyRefSnapshot() const;
    FMurimEscMenuSnapshot GetEscMenuSnapshot() const;
    FMurimWorldStateSnapshot GetWorldStateSnapshot() const;
    bool SetDeterministicCameraAndWorld(const FMurimCameraPoseSpec& Pose, int32 TickOfDay, Murim::ESeason Season,
                                        Murim::EWeather Weather, int32 WetPpm, int32 SnowPpm, int64 Year = 1,
                                        int32 Day = 1, bool bPauseClock = true, bool bImmediateWeather = true);
#endif

private:
    void InstallNavigationSuppression();
    void RestoreNavigationConfig();
    void ApplyStartupDisplaySettings();
    void HandlePostLoadMapWithWorld(UWorld* LoadedWorld);
    bool HandleCoreTicker(float DeltaTime);

    void BindController(AMurimPlayerController* Controller);
    void UnbindController();
    void BindViewportClose(UWorld* World);
    void UnbindViewportClose();

    bool AreValleyReadyConditionsMet(UWorld* World);
    void RevealValley();
    void ShowLoadingWidget(UWorld* World);
    void HideLoadingWidget();
    void ShowClockPanel(UWorld* World);
    void ShowKeyReference();
    void HideKeyReference();
    void OpenEscMenu();
    void CloseEscMenu();
    void ClearAllWidgets();

    UMurimWorldSubsystem* GetActiveWorldSubsystem() const;
    bool IsPlayingInputAllowed() const;
    static void AddWidgetIfViewportPresent(UWorld* World, UUserWidget* Widget, int32 ZOrder);

    TWeakObjectPtr<UWorld> ActiveWorld;
    TWeakObjectPtr<AMurimPlayerController> ActiveController;

    UPROPERTY(Transient)
    TObjectPtr<ULevelStreamingDynamic> StreamedHomeValley;

    UPROPERTY(Transient)
    TObjectPtr<UMurimLoadingScreen> LoadingWidget;

    UPROPERTY(Transient)
    TObjectPtr<UMurimClockPanel> ClockPanelWidget;

    UPROPERTY(Transient)
    TObjectPtr<UMurimKeyReference> KeyReferenceWidget;

    UPROPERTY(Transient)
    TObjectPtr<UMurimEscMenu> EscMenuWidget;

    TSharedPtr<FNavigationConfig> PreviousNavigationConfig;
    FTSTicker::FDelegateHandle TickerHandle;
    FDelegateHandle PostLoadMapHandle;
    FDelegateHandle DeactivateHandle;
    FDelegateHandle ReactivateHandle;
    FDelegateHandle MenuRequestedHandle;
    FDelegateHandle KeyRefRequestedHandle;
    FDelegateHandle EscResumeHandle;
    FDelegateHandle EscQuitHandle;

    TFunction<void()> TestExitCallback;
    FIntPoint AppliedResolution = FIntPoint(1920, 1080);
    EWindowMode::Type AppliedWindowMode = EWindowMode::WindowedFullscreen;
    int32 ReadyFramesRendered = 0;

    bool bBootActive = false;
    bool bValleyRevealed = false;
    bool bLoadingVisible = false;
    bool bClockPanelVisible = false;
    bool bKeyReferenceVisible = false;
    bool bEscMenuVisible = false;
    bool bExitRequested = false;
    bool bUseTestHomeValleyReadyOverride = false;
    bool bTestHomeValleyReady = false;
    bool bGrassPrioritized = false;
    bool bBoundViewportClose = false;
};
