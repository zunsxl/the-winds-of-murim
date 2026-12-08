#include "UI/MurimUISubsystem.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"

namespace
{
	void RemoveWidgetCleanly(UUserWidget* Widget)
	{
		if (Widget && Widget->IsInViewport())
		{
			Widget->RemoveFromParent();
		}
	}

	void SetWidgetShown(UUserWidget* Widget, bool bShow, ESlateVisibility ShownVis)
	{
		if (Widget)
		{
			Widget->SetVisibility(bShow ? ShownVis : ESlateVisibility::Collapsed);
		}
	}
}

bool UMurimUISubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World != nullptr && World->IsGameWorld();
}

void UMurimUISubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	StyleHelper = NewObject<UMurimUIStyleHelper>(this);
	StyleHelper->LoadThemeConfig();
}

void UMurimUISubsystem::Deinitialize()
{
	if (AMurimGameMode* GM = CachedGameMode.Get())
	{
		GM->OnSessionStateChanged().Remove(SessionChangedHandle);
		GM->OnHudVisibilityChanged().Remove(HudVisChangedHandle);
	}
	SessionChangedHandle.Reset();
	HudVisChangedHandle.Reset();

#if !UE_BUILD_SHIPPING
	if (UMurimPlaytestHookSubsystem* Hooks = CachedPlaytestHooks.Get())
	{
		Hooks->ClearUiHookHandler();
	}
#endif

	if (HudBarWidget)
	{
		HudBarWidget->BindToTimeWeather(nullptr);
	}
	if (CursorWidget)
	{
		CursorWidget->BindToPlayerController(nullptr);
	}

	RemoveWidgetCleanly(TitleScreenWidget);
	RemoveWidgetCleanly(HudBarWidget);
	RemoveWidgetCleanly(CompassWidget);
	RemoveWidgetCleanly(PauseMenuWidget);
	RemoveWidgetCleanly(SettingsModalWidget);
	RemoveWidgetCleanly(CursorWidget);

	TitleScreenWidget = nullptr;
	HudBarWidget = nullptr;
	CompassWidget = nullptr;
	PauseMenuWidget = nullptr;
	SettingsModalWidget = nullptr;
	CursorWidget = nullptr;
	bUiInitialized = false;

	Super::Deinitialize();
}

void UMurimUISubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	EnsureUiInitialized();
}

void UMurimUISubsystem::EnsureUiInitialized()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!StyleHelper)
	{
		StyleHelper = NewObject<UMurimUIStyleHelper>(this);
		StyleHelper->LoadThemeConfig();
	}
	if (!bUiInitialized)
	{
		CreateWidgetsIfNeeded(*World);
		BindWorldDelegates(*World);
		bUiInitialized = true;
	}
	RefreshAllWidgetVisibility();
}

void UMurimUISubsystem::CreateWidgetsIfNeeded(UWorld& World)
{
	if (!TitleScreenWidget)
	{
		TitleScreenWidget = CreateWidget<UMurimTitleScreenWidget>(&World);
	}
	if (!HudBarWidget)
	{
		HudBarWidget = CreateWidget<UMurimHudBarWidget>(&World);
	}
	if (!CompassWidget)
	{
		CompassWidget = CreateWidget<UMurimCompassWidget>(&World);
	}
	if (!PauseMenuWidget)
	{
		PauseMenuWidget = CreateWidget<UMurimPauseMenuWidget>(&World);
	}
	if (!SettingsModalWidget)
	{
		SettingsModalWidget = CreateWidget<UMurimSettingsModalWidget>(&World);
	}
	if (!CursorWidget)
	{
		CursorWidget = CreateWidget<UMurimCursorWidget>(&World);
	}

	UMurimBaseWidget* AllWidgets[] = {
		TitleScreenWidget, HudBarWidget, CompassWidget, PauseMenuWidget, SettingsModalWidget, CursorWidget
	};
	for (UMurimBaseWidget* Widget : AllWidgets)
	{
		if (Widget)
		{
			Widget->SetStyleHelper(StyleHelper);
			Widget->EnsureWidgetTreeBuilt();
		}
	}

	AddWidgetToViewportIfAvailable(HudBarWidget, 10);
	AddWidgetToViewportIfAvailable(CompassWidget, 10);
	AddWidgetToViewportIfAvailable(TitleScreenWidget, 20);
	AddWidgetToViewportIfAvailable(PauseMenuWidget, 30);
	AddWidgetToViewportIfAvailable(SettingsModalWidget, 40);
}

void UMurimUISubsystem::AddWidgetToViewportIfAvailable(UMurimBaseWidget* Widget, int32 ZOrder)
{
	UWorld* World = GetWorld();
	if (!Widget || !World || !GEngine || !GEngine->GameViewport)
	{
		return;
	}
	if (World->GetGameInstance() && World->GetFirstPlayerController() && !Widget->IsInViewport())
	{
		Widget->AddToViewport(ZOrder);
	}
}

void UMurimUISubsystem::BindWorldDelegates(UWorld& World)
{
	if (AMurimGameMode* GM = World.GetAuthGameMode<AMurimGameMode>())
	{
		CachedGameMode = GM;
		if (!SessionChangedHandle.IsValid())
		{
			SessionChangedHandle = GM->OnSessionStateChanged().AddUObject(this, &UMurimUISubsystem::HandleSessionStateChanged);
		}
		if (!HudVisChangedHandle.IsValid())
		{
			HudVisChangedHandle = GM->OnHudVisibilityChanged().AddUObject(this, &UMurimUISubsystem::HandleHudVisibilityChanged);
		}
		CachedSessionState = GM->GetSessionState();
		bCachedHudHidden = GM->IsHudHidden();
		if (CompassWidget)
		{
			CompassWidget->SetCameraRig(GM->GetCameraRig());
		}
	}

	if (UMurimTimeWeatherSubsystem* TW = World.GetSubsystem<UMurimTimeWeatherSubsystem>())
	{
		if (HudBarWidget)
		{
			HudBarWidget->BindToTimeWeather(TW);
		}
	}

	if (AMurimPlayerController* PC = Cast<AMurimPlayerController>(World.GetFirstPlayerController()))
	{
		if (CursorWidget)
		{
			CursorWidget->BindToPlayerController(PC);
			if (PC->IsLocalController() && GEngine && GEngine->GameViewport)
			{
				PC->SetMouseCursorWidget(EMouseCursor::Default, CursorWidget);
			}
		}
	}

#if !UE_BUILD_SHIPPING
	if (UGameInstance* GI = World.GetGameInstance())
	{
		if (UMurimPlaytestHookSubsystem* Hooks = GI->GetSubsystem<UMurimPlaytestHookSubsystem>())
		{
			CachedPlaytestHooks = Hooks;
			Hooks->SetUiHookHandler(FMurimPlaytestUiHook::CreateUObject(this, &UMurimUISubsystem::HandlePlaytestUiStep));
		}
	}
#endif
}

void UMurimUISubsystem::HandleSessionStateChanged(EMurimGameSessionState NewState)
{
	CachedSessionState = NewState;
	if (AMurimGameMode* GM = CachedGameMode.Get())
	{
		bCachedHudHidden = GM->IsHudHidden();
		if (CompassWidget && GM->GetCameraRig())
		{
			CompassWidget->SetCameraRig(GM->GetCameraRig());
		}
	}
	if (NewState == EMurimGameSessionState::SettingsModal && SettingsModalWidget)
	{
		SettingsModalWidget->RefreshFromSettings();
	}
	if (NewState != EMurimGameSessionState::LiveValley)
	{
		UMurimUIStyleHelper::NotifyPointerOverHud(GetWorld(), false);
	}
	RefreshAllWidgetVisibility();
}

void UMurimUISubsystem::HandleHudVisibilityChanged(bool bInHidden)
{
	bCachedHudHidden = bInHidden;
	if (bInHidden)
	{
		UMurimUIStyleHelper::NotifyPointerOverHud(GetWorld(), false);
	}
	RefreshAllWidgetVisibility();
}

void UMurimUISubsystem::RefreshAllWidgetVisibility()
{
	const EMurimGameSessionState State = CachedSessionState;
	const EMurimModalCaller Caller = CachedGameMode.IsValid() ? CachedGameMode->GetSettingsCaller() : EMurimModalCaller::None;
	const bool bShowHudInState = (State == EMurimGameSessionState::LiveValley || State == EMurimGameSessionState::PauseMenu
		|| (State == EMurimGameSessionState::SettingsModal && Caller == EMurimModalCaller::PauseMenu));
	const bool bShowHud = bShowHudInState && !bCachedHudHidden;

	SetWidgetShown(TitleScreenWidget, State == EMurimGameSessionState::TitleScreen, ESlateVisibility::Visible);
	SetWidgetShown(HudBarWidget, bShowHud, ESlateVisibility::SelfHitTestInvisible);
	SetWidgetShown(CompassWidget, bShowHud, ESlateVisibility::SelfHitTestInvisible);
	SetWidgetShown(PauseMenuWidget, State == EMurimGameSessionState::PauseMenu, ESlateVisibility::Visible);
	SetWidgetShown(SettingsModalWidget, State == EMurimGameSessionState::SettingsModal, ESlateVisibility::Visible);

	if (bShowHud && HudBarWidget)
	{
		HudBarWidget->RefreshFromTimeWeather();
	}
	if (bShowHud && CompassWidget)
	{
		CompassWidget->SyncFromCameraRig();
	}
}

bool UMurimUISubsystem::IsHudActuallyVisible() const
{
	return HudBarWidget && HudBarWidget->GetVisibility() != ESlateVisibility::Collapsed
		&& CompassWidget && CompassWidget->GetVisibility() != ESlateVisibility::Collapsed;
}

#if !UE_BUILD_SHIPPING
bool UMurimUISubsystem::HandlePlaytestUiStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("ui_click"))
	{
		return HandlePlaytestUiClick(Step.Target);
	}
	if (Step.Op == TEXT("assert_ui"))
	{
		return HandlePlaytestAssertUi(Step);
	}
	if (Step.Op == TEXT("ui_open_settings"))
	{
		if (AMurimGameMode* GM = CachedGameMode.Get())
		{
			const EMurimModalCaller Caller = (GM->GetSessionState() == EMurimGameSessionState::TitleScreen)
				? EMurimModalCaller::TitleScreen
				: EMurimModalCaller::PauseMenu;
			GM->OpenSettingsModal(Caller);
		}
		return true;
	}
	if (!SettingsModalWidget)
	{
		return false;
	}
	if (Step.Op == TEXT("ui_close_settings"))
	{
		SettingsModalWidget->ClickBack();
		return true;
	}
	if (Step.Op == TEXT("ui_set_window_mode"))
	{
		SettingsModalWidget->SetPendingWindowMode(static_cast<EMurimWindowModeOption>(FMath::Clamp(Step.Speed, 0, 2)));
		return true;
	}
	if (Step.Op == TEXT("ui_set_resolution"))
	{
		SettingsModalWidget->SetPendingResolution(Step.Width, Step.Height);
		return true;
	}
	if (Step.Op == TEXT("ui_set_vsync"))
	{
		SettingsModalWidget->SetPendingVSync(Step.bFlag);
		return true;
	}
	if (Step.Op == TEXT("ui_set_edge_pan"))
	{
		SettingsModalWidget->SetScreenEdgePanning(Step.bFlag);
		return true;
	}
	if (Step.Op == TEXT("ui_set_sensitivity"))
	{
		SettingsModalWidget->SetCameraSensitivity(Step.Sensitivity);
		return true;
	}
	return false;
}

bool UMurimUISubsystem::HandlePlaytestUiClick(const FString& Target)
{
	struct FUiClickEntry
	{
		const TCHAR* Name;
		UObject* Widget;
		TFunction<void()> Action;
	};
	const FUiClickEntry Entries[] = {
		{TEXT("start"), TitleScreenWidget, [this]() { TitleScreenWidget->ClickStart(); }},
		{TEXT("title_settings"), TitleScreenWidget, [this]() { TitleScreenWidget->ClickSettings(); }},
		{TEXT("title_quit"), TitleScreenWidget, [this]() { TitleScreenWidget->ClickQuit(); }},
		{TEXT("resume"), PauseMenuWidget, [this]() { PauseMenuWidget->ClickResume(); }},
		{TEXT("pause_settings"), PauseMenuWidget, [this]() { PauseMenuWidget->ClickSettings(); }},
		{TEXT("return_to_title"), PauseMenuWidget, [this]() { PauseMenuWidget->ClickReturnToTitle(); }},
		{TEXT("pause_quit"), PauseMenuWidget, [this]() { PauseMenuWidget->ClickQuit(); }},
		{TEXT("compass"), CompassWidget, [this]() { CompassWidget->ClickCompass(); }},
		{TEXT("hud_pause"), HudBarWidget, [this]() { HudBarWidget->ClickPauseButton(); }},
		{TEXT("hud_menu"), HudBarWidget, [this]() { HudBarWidget->ClickMenuButton(); }},
		{TEXT("apply"), SettingsModalWidget, [this]() { SettingsModalWidget->ClickApplyDisplay(); }},
		{TEXT("back"), SettingsModalWidget, [this]() { SettingsModalWidget->ClickBack(); }}
	};
	for (const FUiClickEntry& Entry : Entries)
	{
		if (Target == Entry.Name && Entry.Widget)
		{
			Entry.Action();
			return true;
		}
	}
	return false;
}

bool UMurimUISubsystem::HandlePlaytestAssertUi(const FMurimPlaytestStep& Step) const
{
	if (Step.Target == TEXT("hud_visible"))
	{
		return IsHudActuallyVisible() == Step.bFlag;
	}
	if (Step.Target == TEXT("apply_enabled") && SettingsModalWidget)
	{
		return SettingsModalWidget->IsApplyButtonEnabled() == Step.bFlag;
	}
	if (Step.Target == TEXT("resolution_enabled") && SettingsModalWidget)
	{
		return SettingsModalWidget->IsResolutionDropdownEnabled() == Step.bFlag;
	}
	return false;
}
#endif
