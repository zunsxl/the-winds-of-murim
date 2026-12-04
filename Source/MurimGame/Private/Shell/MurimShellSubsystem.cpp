#include "Shell/MurimShellSubsystem.h"

#include "Camera/MurimCameraPawn.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LevelStreamingDynamic.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/NavigationConfig.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GenericPlatform/GenericApplication.h"
#include "LandscapeProxy.h"
#include "LandscapeSubsystem.h"
#include "Misc/App.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "Player/MurimPlayerController.h"
#include "ShaderPipelineCache.h"
#include "UI/MurimClockPanel.h"
#include "UI/MurimEscMenu.h"
#include "UI/MurimKeyReference.h"
#include "UI/MurimLoadingScreen.h"
#include "UObject/UObjectGlobals.h"
#include "Widgets/SWindow.h"
#include "World/MurimWorldSubsystem.h"

#if WITH_EDITOR
#include "ShaderCompiler.h"
#endif

#if !UE_BUILD_SHIPPING
#include "Sky/MurimSkyDirector.h"
#endif

namespace
{
template <typename TWidget> TSubclassOf<TWidget> ResolveWidgetClass(const TCHAR* PackagePath, const TCHAR* ClassPath)
{
    if (FPackageName::DoesPackageExist(PackagePath))
    {
        if (UClass* Loaded = LoadClass<TWidget>(nullptr, ClassPath))
        {
            return Loaded;
        }
    }
    return TWidget::StaticClass();
}

bool CheckLandscapeGrassReady(UWorld* World, bool& bInOutPrioritized)
{
    if (!World)
    {
        return true;
    }
    if (!bInOutPrioritized)
    {
        bInOutPrioritized = true;
        if (ULandscapeSubsystem* LandscapeSub = World->GetSubsystem<ULandscapeSubsystem>())
        {
            LandscapeSub->PrioritizeGrassCreation(true);
        }
    }
    for (TActorIterator<ALandscapeProxy> It(World); It; ++It)
    {
        const ALandscapeProxy* Proxy = *It;
        if (!Proxy)
        {
            continue;
        }
        if (!Proxy->AsyncFoliageTasks.IsEmpty())
        {
            return false;
        }
        for (const FCachedLandscapeFoliage::FGrassComp& Comp : Proxy->FoliageCache.CachedGrassComps)
        {
            if (Comp.Pending || Comp.PendingRemovalRebuild)
            {
                return false;
            }
        }
#if WITH_EDITOR
        if (Proxy->GetOutdatedGrassMapCount() > 0)
        {
            return false;
        }
#endif
    }
    return true;
}
} // namespace

void UMurimShellSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);

    InstallNavigationSuppression();
    ApplyStartupDisplaySettings();

    DeactivateHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
        this, &UMurimShellSubsystem::HandleApplicationWillDeactivate);
    ReactivateHandle = FCoreDelegates::ApplicationHasReactivatedDelegate.AddUObject(
        this, &UMurimShellSubsystem::HandleApplicationHasReactivated);
    PostLoadMapHandle =
        FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &UMurimShellSubsystem::HandlePostLoadMapWithWorld);
    TickerHandle = FTSTicker::GetCoreTicker().AddTicker(
        FTickerDelegate::CreateUObject(this, &UMurimShellSubsystem::HandleCoreTicker), 0.0f);
}

void UMurimShellSubsystem::Deinitialize()
{
    if (TickerHandle.IsValid())
    {
        FTSTicker::GetCoreTicker().RemoveTicker(TickerHandle);
        TickerHandle.Reset();
    }
    if (PostLoadMapHandle.IsValid())
    {
        FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadMapHandle);
        PostLoadMapHandle.Reset();
    }
    if (DeactivateHandle.IsValid())
    {
        FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(DeactivateHandle);
        DeactivateHandle.Reset();
    }
    if (ReactivateHandle.IsValid())
    {
        FCoreDelegates::ApplicationHasReactivatedDelegate.Remove(ReactivateHandle);
        ReactivateHandle.Reset();
    }

    UnbindViewportClose();
    ClearAllWidgets();
    UnbindController();
    RestoreNavigationConfig();

    StreamedHomeValley = nullptr;
    ActiveWorld.Reset();
    TestExitCallback = nullptr;

    Super::Deinitialize();
}

void UMurimShellSubsystem::StartBootSequence(UWorld* World)
{
    if (!World)
    {
        return;
    }

    ClearAllWidgets();
    UnbindViewportClose();
    UnbindController();

    ActiveWorld = World;
    StreamedHomeValley = nullptr;
    bBootActive = true;
    bValleyRevealed = false;
    bGrassPrioritized = false;
    bExitRequested = false;
    ReadyFramesRendered = 0;

    if (UMurimWorldSubsystem* WorldSub = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        WorldSub->SetHold(Murim::EHold::Loading, true);
    }

    if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
    {
        BindController(PC);
        PC->SetInputMappingEnabled(false);
    }
    BindViewportClose(World);
    ShowLoadingWidget(World);

    if (!bUseTestHomeValleyReadyOverride && FPackageName::DoesPackageExist(TEXT("/Game/Maps/HomeValley")))
    {
        bool bLoaded = false;
        StreamedHomeValley = ULevelStreamingDynamic::LoadLevelInstance(
            World, TEXT("/Game/Maps/HomeValley"), FVector::ZeroVector, FRotator::ZeroRotator, bLoaded);
    }
}

void UMurimShellSubsystem::TickLoading(float DeltaTime)
{
    (void)DeltaTime;
    if (!bBootActive || bValleyRevealed)
    {
        return;
    }

    UWorld* World = ActiveWorld.Get();
    if (!World)
    {
        return;
    }

    if (!AreValleyReadyConditionsMet(World))
    {
        ReadyFramesRendered = 0;
        return;
    }

    ++ReadyFramesRendered;
    if (ReadyFramesRendered >= RequiredReadyFrames)
    {
        RevealValley();
    }
}

void UMurimShellSubsystem::BindRevealedWorldForTest(UWorld* World)
{
    if (!World)
    {
        return;
    }
    ClearAllWidgets();
    UnbindViewportClose();
    UnbindController();

    ActiveWorld = World;
    bBootActive = false;
    bValleyRevealed = true;
    bExitRequested = false;

    if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController()))
    {
        BindController(PC);
        PC->ApplyGameInputMode();
        PC->SetInputMappingEnabled(true);
    }
    BindViewportClose(World);
    if (UMurimWorldSubsystem* WorldSub = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        WorldSub->SetHold(Murim::EHold::Loading, false);
    }
    ShowClockPanel(World);
}

void UMurimShellSubsystem::SetTestHomeValleyReadyOverride(bool bEnableOverride, bool bReady)
{
    bUseTestHomeValleyReadyOverride = bEnableOverride;
    bTestHomeValleyReady = bReady;
}

void UMurimShellSubsystem::SetExitCallbackForTest(TFunction<void()> InCallback)
{
    TestExitCallback = MoveTemp(InCallback);
}

void UMurimShellSubsystem::HandleApplicationWillDeactivate()
{
    if (UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem())
    {
        WorldSub->SetHold(Murim::EHold::Unfocused, true);
    }
    if (AMurimPlayerController* PC = ActiveController.Get())
    {
        PC->FlushInputsForFocusLoss();
    }
}

void UMurimShellSubsystem::HandleApplicationHasReactivated()
{
    if (UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem())
    {
        WorldSub->SetHold(Murim::EHold::Unfocused, false);
    }
    if (bValleyRevealed)
    {
        if (AMurimPlayerController* PC = ActiveController.Get())
        {
            PC->ApplyGameInputMode();
        }
    }
}

bool UMurimShellSubsystem::HandleSystemWindowClose()
{
    RequestQuit();
    return true;
}

void UMurimShellSubsystem::RequestQuit()
{
    bExitRequested = true;
    if (TestExitCallback)
    {
        TestExitCallback();
        return;
    }
    FPlatformMisc::RequestExit(false);
}

void UMurimShellSubsystem::HandleKeyReferenceRequested()
{
    if (!IsPlayingInputAllowed() || bEscMenuVisible)
    {
        return;
    }
    if (bKeyReferenceVisible)
    {
        HideKeyReference();
    }
    else
    {
        ShowKeyReference();
    }
}

void UMurimShellSubsystem::HandleMenuRequested()
{
    if (!IsPlayingInputAllowed())
    {
        return;
    }
    if (bEscMenuVisible)
    {
        ResumeFromMenu();
        return;
    }
    if (bKeyReferenceVisible)
    {
        HideKeyReference();
        return;
    }
    OpenEscMenu();
}

void UMurimShellSubsystem::ResumeFromMenu()
{
    if (!bEscMenuVisible)
    {
        return;
    }
    CloseEscMenu();
    if (UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem())
    {
        WorldSub->SetHold(Murim::EHold::Menu, false);
    }
}

void UMurimShellSubsystem::InstallNavigationSuppression()
{
    if (!FSlateApplication::IsInitialized())
    {
        return;
    }
    PreviousNavigationConfig = FSlateApplication::Get().GetNavigationConfig();
    TSharedRef<FNavigationConfig> NoNavConfig = MakeShared<FNavigationConfig>();
    NoNavConfig->bTabNavigation = false;
    NoNavConfig->bKeyNavigation = false;
    NoNavConfig->bAnalogNavigation = false;
    FSlateApplication::Get().SetNavigationConfig(NoNavConfig);
}

void UMurimShellSubsystem::RestoreNavigationConfig()
{
    if (FSlateApplication::IsInitialized() && PreviousNavigationConfig.IsValid())
    {
        FSlateApplication::Get().SetNavigationConfig(PreviousNavigationConfig.ToSharedRef());
    }
    PreviousNavigationConfig.Reset();
}

void UMurimShellSubsystem::ApplyStartupDisplaySettings()
{
    AppliedWindowMode = EWindowMode::WindowedFullscreen;
    AppliedResolution = FIntPoint(1920, 1080);

    if (FSlateApplication::IsInitialized())
    {
        FDisplayMetrics Metrics;
        FDisplayMetrics::RebuildDisplayMetrics(Metrics);
        if (Metrics.PrimaryDisplayWidth > 0 && Metrics.PrimaryDisplayHeight > 0)
        {
            AppliedResolution = FIntPoint(Metrics.PrimaryDisplayWidth, Metrics.PrimaryDisplayHeight);
        }
    }

    const bool bRenderingOffScreen =
        FSlateApplication::IsInitialized() && FSlateApplication::Get().IsRenderingOffScreen();
    if (!GIsEditor && !IsRunningCommandlet() && !bRenderingOffScreen && GEngine)
    {
        if (UGameUserSettings* Settings = GEngine->GetGameUserSettings())
        {
            Settings->SetFullscreenMode(EWindowMode::WindowedFullscreen);
            Settings->SetScreenResolution(AppliedResolution);
            Settings->ApplyResolutionSettings(false);
        }
        if (UGameViewportClient* Viewport = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr)
        {
            if (TSharedPtr<SWindow> Window = Viewport->GetWindow())
            {
                Window->SetWindowMode(EWindowMode::WindowedFullscreen);
            }
        }
    }
}

void UMurimShellSubsystem::HandlePostLoadMapWithWorld(UWorld* LoadedWorld)
{
    if (!LoadedWorld || !LoadedWorld->IsGameWorld())
    {
        return;
    }
    if (LoadedWorld->GetGameInstance() != GetGameInstance())
    {
        return;
    }
    if (!bBootActive && !bValleyRevealed && LoadedWorld->GetMapName().Contains(TEXT("Boot")))
    {
        StartBootSequence(LoadedWorld);
    }
}

bool UMurimShellSubsystem::HandleCoreTicker(float DeltaTime)
{
    TickLoading(DeltaTime);
    return true;
}

void UMurimShellSubsystem::BindController(AMurimPlayerController* Controller)
{
    UnbindController();
    if (!Controller)
    {
        return;
    }
    ActiveController = Controller;
    MenuRequestedHandle = Controller->OnMenuRequested.AddUObject(this, &UMurimShellSubsystem::HandleMenuRequested);
    KeyRefRequestedHandle =
        Controller->OnKeyReferenceRequested.AddUObject(this, &UMurimShellSubsystem::HandleKeyReferenceRequested);
}

void UMurimShellSubsystem::UnbindController()
{
    if (AMurimPlayerController* PC = ActiveController.Get())
    {
        if (MenuRequestedHandle.IsValid())
        {
            PC->OnMenuRequested.Remove(MenuRequestedHandle);
        }
        if (KeyRefRequestedHandle.IsValid())
        {
            PC->OnKeyReferenceRequested.Remove(KeyRefRequestedHandle);
        }
    }
    MenuRequestedHandle.Reset();
    KeyRefRequestedHandle.Reset();
    ActiveController.Reset();
}

void UMurimShellSubsystem::BindViewportClose(UWorld* World)
{
    if (!World || GIsEditor || bBoundViewportClose)
    {
        return;
    }
    if (UGameViewportClient* Viewport = World->GetGameViewport())
    {
        Viewport->OnWindowCloseRequested().BindUObject(this, &UMurimShellSubsystem::HandleSystemWindowClose);
        bBoundViewportClose = true;
    }
}

void UMurimShellSubsystem::UnbindViewportClose()
{
    if (!bBoundViewportClose)
    {
        return;
    }
    bBoundViewportClose = false;
    if (const UWorld* World = ActiveWorld.Get())
    {
        if (UGameViewportClient* Viewport = World->GetGameViewport())
        {
            Viewport->OnWindowCloseRequested().Unbind();
        }
    }
}

bool UMurimShellSubsystem::AreValleyReadyConditionsMet(UWorld* World)
{
    const bool bLevelReady =
        bUseTestHomeValleyReadyOverride
            ? bTestHomeValleyReady
            : (StreamedHomeValley && StreamedHomeValley->IsLevelLoaded() && StreamedHomeValley->IsLevelVisible());
    if (!bLevelReady)
    {
        return false;
    }

    if (FShaderPipelineCache::NumPrecompilesRemaining() > 0)
    {
        return false;
    }

#if WITH_EDITOR
    if (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())
    {
        return false;
    }
#endif

    return CheckLandscapeGrassReady(World, bGrassPrioritized);
}

void UMurimShellSubsystem::RevealValley()
{
    UWorld* World = ActiveWorld.Get();
    if (!World)
    {
        return;
    }

    AMurimPlayerController* PC = ActiveController.Get();
    if (!PC)
    {
        PC = Cast<AMurimPlayerController>(World->GetFirstPlayerController());
        BindController(PC);
    }

    if (PC)
    {
        if (AMurimCameraPawn* CamPawn = Cast<AMurimCameraPawn>(PC->GetPawn()))
        {
            CamPawn->InitializeFocusZFromGround();
        }
    }

    HideLoadingWidget();
    ShowClockPanel(World);

    if (PC)
    {
        PC->ApplyGameInputMode();
        PC->SetInputMappingEnabled(true);
    }
    if (UMurimWorldSubsystem* WorldSub = World->GetSubsystem<UMurimWorldSubsystem>())
    {
        WorldSub->SetHold(Murim::EHold::Loading, false);
    }

    bBootActive = false;
    bValleyRevealed = true;
}

void UMurimShellSubsystem::ShowLoadingWidget(UWorld* World)
{
    if (!LoadingWidget)
    {
        const TSubclassOf<UMurimLoadingScreen> LoadingClass = ResolveWidgetClass<UMurimLoadingScreen>(
            TEXT("/Game/UI/WBP_Loading"), TEXT("/Game/UI/WBP_Loading.WBP_Loading_C"));
        LoadingWidget = CreateWidget<UMurimLoadingScreen>(World, LoadingClass);
    }
    AddWidgetIfViewportPresent(World, LoadingWidget, 100);
    bLoadingVisible = (LoadingWidget != nullptr);
}

void UMurimShellSubsystem::HideLoadingWidget()
{
    if (LoadingWidget)
    {
        LoadingWidget->RemoveFromParent();
    }
    bLoadingVisible = false;
}

void UMurimShellSubsystem::ShowClockPanel(UWorld* World)
{
    if (!ClockPanelWidget)
    {
        const TSubclassOf<UMurimClockPanel> ClockClass = ResolveWidgetClass<UMurimClockPanel>(
            TEXT("/Game/UI/WBP_ClockPanel"), TEXT("/Game/UI/WBP_ClockPanel.WBP_ClockPanel_C"));
        ClockPanelWidget = CreateWidget<UMurimClockPanel>(World, ClockClass);
    }
    if (ClockPanelWidget)
    {
        AddWidgetIfViewportPresent(World, ClockPanelWidget, 10);
        ClockPanelWidget->BindToWorldSubsystem(World->GetSubsystem<UMurimWorldSubsystem>());
        if (AMurimPlayerController* PC = ActiveController.Get())
        {
            PC->RegisterPointerBlocker(ClockPanelWidget);
        }
    }
    bClockPanelVisible = (ClockPanelWidget != nullptr);
}

void UMurimShellSubsystem::ShowKeyReference()
{
    UWorld* World = ActiveWorld.Get();
    if (!World)
    {
        return;
    }
    if (!KeyReferenceWidget)
    {
        const TSubclassOf<UMurimKeyReference> KeyRefClass = ResolveWidgetClass<UMurimKeyReference>(
            TEXT("/Game/UI/WBP_KeyReference"), TEXT("/Game/UI/WBP_KeyReference.WBP_KeyReference_C"));
        KeyReferenceWidget = CreateWidget<UMurimKeyReference>(World, KeyRefClass);
    }
    if (KeyReferenceWidget)
    {
        AddWidgetIfViewportPresent(World, KeyReferenceWidget, 20);
        if (AMurimPlayerController* PC = ActiveController.Get())
        {
            PC->RegisterPointerBlocker(KeyReferenceWidget);
        }
        bKeyReferenceVisible = true;
    }
}

void UMurimShellSubsystem::HideKeyReference()
{
    if (KeyReferenceWidget)
    {
        if (AMurimPlayerController* PC = ActiveController.Get())
        {
            PC->UnregisterPointerBlocker(KeyReferenceWidget);
        }
        KeyReferenceWidget->RemoveFromParent();
    }
    bKeyReferenceVisible = false;
}

void UMurimShellSubsystem::OpenEscMenu()
{
    UWorld* World = ActiveWorld.Get();
    if (!World)
    {
        return;
    }
    if (!EscMenuWidget)
    {
        const TSubclassOf<UMurimEscMenu> MenuClass =
            ResolveWidgetClass<UMurimEscMenu>(TEXT("/Game/UI/WBP_EscMenu"), TEXT("/Game/UI/WBP_EscMenu.WBP_EscMenu_C"));
        EscMenuWidget = CreateWidget<UMurimEscMenu>(World, MenuClass);
    }
    if (EscMenuWidget)
    {
        if (EscResumeHandle.IsValid())
        {
            EscMenuWidget->OnResumeRequested.Remove(EscResumeHandle);
        }
        if (EscQuitHandle.IsValid())
        {
            EscMenuWidget->OnQuitRequested.Remove(EscQuitHandle);
        }
        EscResumeHandle = EscMenuWidget->OnResumeRequested.AddUObject(this, &UMurimShellSubsystem::ResumeFromMenu);
        EscQuitHandle = EscMenuWidget->OnQuitRequested.AddUObject(this, &UMurimShellSubsystem::RequestQuit);
        AddWidgetIfViewportPresent(World, EscMenuWidget, 30);
        bEscMenuVisible = true;
    }
    if (UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem())
    {
        WorldSub->SetHold(Murim::EHold::Menu, true);
    }
}

void UMurimShellSubsystem::CloseEscMenu()
{
    if (EscMenuWidget)
    {
        if (EscResumeHandle.IsValid())
        {
            EscMenuWidget->OnResumeRequested.Remove(EscResumeHandle);
        }
        if (EscQuitHandle.IsValid())
        {
            EscMenuWidget->OnQuitRequested.Remove(EscQuitHandle);
        }
        EscMenuWidget->RemoveFromParent();
    }
    EscResumeHandle.Reset();
    EscQuitHandle.Reset();
    bEscMenuVisible = false;
}

void UMurimShellSubsystem::ClearAllWidgets()
{
    CloseEscMenu();
    HideKeyReference();
    HideLoadingWidget();
    if (ClockPanelWidget)
    {
        if (AMurimPlayerController* PC = ActiveController.Get())
        {
            PC->UnregisterPointerBlocker(ClockPanelWidget);
        }
        ClockPanelWidget->BindToWorldSubsystem(nullptr);
        ClockPanelWidget->RemoveFromParent();
    }
    bClockPanelVisible = false;
    LoadingWidget = nullptr;
    ClockPanelWidget = nullptr;
    KeyReferenceWidget = nullptr;
    EscMenuWidget = nullptr;
}

UMurimWorldSubsystem* UMurimShellSubsystem::GetActiveWorldSubsystem() const
{
    const UWorld* World = ActiveWorld.Get();
    return World ? World->GetSubsystem<UMurimWorldSubsystem>() : nullptr;
}

bool UMurimShellSubsystem::IsPlayingInputAllowed() const
{
    if (!bValleyRevealed)
    {
        return false;
    }
    const UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem();
    if (!WorldSub)
    {
        return false;
    }
    return !EnumHasAnyFlags(WorldSub->GetHolds(), Murim::EHold::Loading | Murim::EHold::Unfocused);
}

void UMurimShellSubsystem::AddWidgetIfViewportPresent(UWorld* World, UUserWidget* Widget, int32 ZOrder)
{
    if (World && World->GetGameViewport() && Widget && !Widget->IsInViewport())
    {
        Widget->AddToViewport(ZOrder);
    }
}

#if !UE_BUILD_SHIPPING
bool UMurimShellSubsystem::SimulateWidgetClick(FName ButtonName)
{
    if (bBootActive && !bValleyRevealed)
    {
        return false;
    }

    const FString NameStr = ButtonName.ToString();
    if (bEscMenuVisible && EscMenuWidget)
    {
        if (NameStr.Equals(TEXT("Resume"), ESearchCase::IgnoreCase) ||
            NameStr.Equals(TEXT("ResumeButton"), ESearchCase::IgnoreCase))
        {
            EscMenuWidget->HandleResumeClicked();
            return true;
        }
        if (NameStr.Equals(TEXT("Quit"), ESearchCase::IgnoreCase) ||
            NameStr.Equals(TEXT("QuitButton"), ESearchCase::IgnoreCase))
        {
            EscMenuWidget->HandleQuitClicked();
            return true;
        }
        // Veil covers the viewport while EscMenu is open, blocking ClockPanel clicks (§3.9.2).
        return false;
    }

    if (!IsPlayingInputAllowed() || !bClockPanelVisible || !ClockPanelWidget)
    {
        return false;
    }

    if (NameStr.Equals(TEXT("Pause"), ESearchCase::IgnoreCase) ||
        NameStr.Equals(TEXT("PauseButton"), ESearchCase::IgnoreCase))
    {
        ClockPanelWidget->HandlePauseClicked();
        return true;
    }
    if (NameStr.Equals(TEXT("Ordinary"), ESearchCase::IgnoreCase) ||
        NameStr.Equals(TEXT("OrdinaryButton"), ESearchCase::IgnoreCase))
    {
        ClockPanelWidget->HandleOrdinaryClicked();
        return true;
    }
    if (NameStr.Equals(TEXT("Fast"), ESearchCase::IgnoreCase) ||
        NameStr.Equals(TEXT("FastButton"), ESearchCase::IgnoreCase))
    {
        ClockPanelWidget->HandleFastClicked();
        return true;
    }
    if (NameStr.Equals(TEXT("Fastest"), ESearchCase::IgnoreCase) ||
        NameStr.Equals(TEXT("FastestButton"), ESearchCase::IgnoreCase))
    {
        ClockPanelWidget->HandleFastestClicked();
        return true;
    }
    return false;
}

void UMurimShellSubsystem::SimulateWindowFocusChange(bool bFocused)
{
    if (bFocused)
    {
        HandleApplicationHasReactivated();
    }
    else
    {
        HandleApplicationWillDeactivate();
    }
}

FMurimCameraRigSnapshot UMurimShellSubsystem::GetCameraRigSnapshot() const
{
    if (const AMurimPlayerController* PC = ActiveController.Get())
    {
        if (const AMurimCameraPawn* CamPawn = Cast<AMurimCameraPawn>(PC->GetPawn()))
        {
            return CamPawn->GetCameraRigSnapshot();
        }
    }
    if (const UWorld* World = ActiveWorld.Get())
    {
        if (const APlayerController* PC = World->GetFirstPlayerController())
        {
            if (const AMurimCameraPawn* CamPawn = Cast<AMurimCameraPawn>(PC->GetPawn()))
            {
                return CamPawn->GetCameraRigSnapshot();
            }
        }
    }
    return FMurimCameraRigSnapshot();
}

FMurimClockPanelSnapshot UMurimShellSubsystem::GetClockPanelSnapshot() const
{
    return ClockPanelWidget ? ClockPanelWidget->GetClockPanelSnapshot() : FMurimClockPanelSnapshot();
}

FMurimKeyRefSnapshot UMurimShellSubsystem::GetKeyRefSnapshot() const
{
    return KeyReferenceWidget ? KeyReferenceWidget->GetKeyRefSnapshot() : FMurimKeyRefSnapshot();
}

FMurimEscMenuSnapshot UMurimShellSubsystem::GetEscMenuSnapshot() const
{
    return EscMenuWidget ? EscMenuWidget->GetEscMenuSnapshot() : FMurimEscMenuSnapshot();
}

FMurimWorldStateSnapshot UMurimShellSubsystem::GetWorldStateSnapshot() const
{
    const UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem();
    return WorldSub ? WorldSub->GetWorldStateSnapshot() : FMurimWorldStateSnapshot();
}

bool UMurimShellSubsystem::SetDeterministicCameraAndWorld(const FMurimCameraPoseSpec& Pose, int32 TickOfDay,
                                                          Murim::ESeason Season, Murim::EWeather Weather, int32 WetPpm,
                                                          int32 SnowPpm, int64 Year, int32 Day, bool bPauseClock,
                                                          bool bImmediateWeather)
{
    UMurimWorldSubsystem* WorldSub = GetActiveWorldSubsystem();
    if (!WorldSub ||
        !WorldSub->SetDeterministicWorldState(Year, Season, Day, TickOfDay, Weather, WetPpm, SnowPpm, bPauseClock,
                                              bImmediateWeather))
    {
        return false;
    }

    AMurimCameraPawn* CamPawn = nullptr;
    if (AMurimPlayerController* PC = ActiveController.Get())
    {
        CamPawn = Cast<AMurimCameraPawn>(PC->GetPawn());
        PC->ClearSimulatedCursorPosition();
    }
    if (!CamPawn && ActiveWorld.IsValid())
    {
        if (APlayerController* PC = ActiveWorld->GetFirstPlayerController())
        {
            CamPawn = Cast<AMurimCameraPawn>(PC->GetPawn());
        }
    }
    if (CamPawn)
    {
        CamPawn->ApplyPoseSpec(Pose);
    }

    if (UWorld* World = ActiveWorld.Get())
    {
        for (TActorIterator<AMurimSkyDirector> It(World); It; ++It)
        {
            if (AMurimSkyDirector* Director = *It)
            {
                Director->ApplyCurrentSkyState();
            }
        }
    }

    return true;
}
#endif
