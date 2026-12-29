#include "UI/MurimUISubsystem.h"
#include "Automation/MurimPlaytestHookSubsystem.h"
#include "Blueprint/UserWidget.h"
#include "Camera/MurimPlayerController.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimStartupWorldGuard.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimCompassWidget.h"
#include "UI/MurimCursorWidget.h"
#include "UI/MurimHudBarWidget.h"
#include "UI/MurimPassTimeModalWidget.h"
#include "UI/MurimPauseMenuWidget.h"
#include "UI/MurimReticlePromptWidget.h"
#include "UI/MurimSettingsModalWidget.h"
#include "UI/MurimTitleScreenWidget.h"
#include "UI/MurimUIStyleHelper.h"

namespace
{
void SetWidgetShown(UWidget* Widget, bool bVisible, ESlateVisibility ShownVis)
{
	if (Widget)
	{
		Widget->SetVisibility(bVisible ? ShownVis : ESlateVisibility::Collapsed);
	}
}

bool IsTitleOnlyVisibilityAlreadyActive(EMurimGameSessionState PrevState, EMurimGameSessionState NewState,
                                        bool bUnchangedHud, const UMurimTitleScreenWidget* TitleWidget,
                                        bool bHasOtherWidgets)
{
	return PrevState == EMurimGameSessionState::TitleScreen && NewState == EMurimGameSessionState::TitleScreen &&
	       bUnchangedHud && TitleWidget && TitleWidget->GetVisibility() == ESlateVisibility::Visible && !bHasOtherWidgets;
}
} // namespace

bool UMurimUISubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return MurimStartupWorldGuard::ShouldCreateGameWorldSubsystem(Outer);
}

void UMurimUISubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	// The PreInit culture-change FontCache flush is consumed before LoadMap in FMurimGameModule::HandlePostEngineInit()
	// while the RenderThread is idle, avoiding a late FlushRenderingCommands() stall here.
	StyleHelper = NewObject<UMurimUIStyleHelper>(this, TEXT("MurimUIStyleHelper"));
	StyleHelper->LoadThemeConfig();
}

void UMurimUISubsystem::Deinitialize()
{
	if (AMurimGameMode* GM = CachedGameMode.Get())
	{
		GM->OnSessionStateChanged().Remove(SessionChangedHandle);
		GM->OnHudVisibilityChanged().Remove(HudVisChangedHandle);
		GM->OnPassTimeFadeRequested().Remove(PassTimeFadeHandle);
	}
	SessionChangedHandle.Reset();
	HudVisChangedHandle.Reset();
	PassTimeFadeHandle.Reset();

#if !UE_BUILD_SHIPPING
	if (UMurimPlaytestHookSubsystem* Hooks = CachedPlaytestHooks.Get())
	{
		Hooks->ClearUiHookHandler();
	}
#endif

	CachedGameMode.Reset();
	CachedPlaytestHooks.Reset();
	TitleScreenWidget = nullptr;
	HudBarWidget = nullptr;
	CompassWidget = nullptr;
	ReticlePromptWidget = nullptr;
	PauseMenuWidget = nullptr;
	PassTimeModalWidget = nullptr;
	SettingsModalWidget = nullptr;
	CursorWidget = nullptr;
	CursorPreviewWidget = nullptr;
	InkFadeVeilWidget = nullptr;
	StyleHelper = nullptr;
	FadePhase = EInkFadePhase::Idle;
	InkFadeAlpha = 0.0f;
	bUiInitialized = false;

	Super::Deinitialize();
}

void UMurimUISubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	EnsureUiInitialized();
}

TStatId UMurimUISubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimUISubsystem, STATGROUP_Tickables);
}

bool UMurimUISubsystem::IsTickable() const
{
	return FadePhase != EInkFadePhase::Idle;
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
		StyleHelper = NewObject<UMurimUIStyleHelper>(this, TEXT("MurimUIStyleHelper"));
		StyleHelper->LoadThemeConfig();
	}
	CreateWidgetsIfNeeded(*World);
	BindWorldDelegates(*World);
	bUiInitialized = true;
	RefreshAllWidgetVisibility();
}

void UMurimUISubsystem::InitializeWidgetInstance(UMurimBaseWidget* Widget, int32 ZOrder, bool bStartCollapsed)
{
	if (!Widget)
	{
		return;
	}
	if (!StyleHelper)
	{
		StyleHelper = NewObject<UMurimUIStyleHelper>(this, TEXT("MurimUIStyleHelper"));
		StyleHelper->LoadThemeConfig();
	}
	Widget->SetStyleHelper(StyleHelper);
	Widget->EnsureWidgetTreeBuilt();
	if (bStartCollapsed)
	{
		Widget->SetVisibility(ESlateVisibility::Collapsed);
	}
	if (ZOrder >= 0)
	{
		AddWidgetToViewportIfAvailable(Widget, ZOrder);
	}
}

void UMurimUISubsystem::CreateWidgetsIfNeeded(UWorld& World)
{
	// Construct only TitleScreen and Cursor eagerly; HUD and modal widgets are built lazily on demand.
	if (!TitleScreenWidget)
	{
		TitleScreenWidget = CreateWidget<UMurimTitleScreenWidget>(&World);
		InitializeWidgetInstance(TitleScreenWidget, 20, false);
	}
	if (!CursorWidget)
	{
		CursorWidget = CreateWidget<UMurimCursorWidget>(&World);
		InitializeWidgetInstance(CursorWidget, -1, false);
	}
}

UMurimHudBarWidget* UMurimUISubsystem::GetHudBarWidget()
{
	if (!HudBarWidget)
	{
		if (UWorld* World = GetWorld())
		{
			HudBarWidget = CreateWidget<UMurimHudBarWidget>(World);
			InitializeWidgetInstance(HudBarWidget, 10, true);
			if (HudBarWidget)
			{
				if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
				{
					HudBarWidget->BindToTimeWeather(TW);
				}
			}
		}
	}
	return HudBarWidget;
}

UMurimCompassWidget* UMurimUISubsystem::GetCompassWidget()
{
	if (!CompassWidget)
	{
		if (UWorld* World = GetWorld())
		{
			CompassWidget = CreateWidget<UMurimCompassWidget>(World);
			InitializeWidgetInstance(CompassWidget, 10, true);
			if (CompassWidget)
			{
				const AMurimGameMode* GM =
				    CachedGameMode.IsValid() ? CachedGameMode.Get() : World->GetAuthGameMode<AMurimGameMode>();
				if (GM && GM->GetGhostCamera())
				{
					CompassWidget->SetGhostCamera(GM->GetGhostCamera());
				}
			}
		}
	}
	return CompassWidget;
}

UMurimReticlePromptWidget* UMurimUISubsystem::GetReticlePromptWidget()
{
	if (!ReticlePromptWidget)
	{
		if (UWorld* World = GetWorld())
		{
			ReticlePromptWidget = CreateWidget<UMurimReticlePromptWidget>(World);
			InitializeWidgetInstance(ReticlePromptWidget, 12, true);
			if (ReticlePromptWidget)
			{
				const AMurimGameMode* GM =
				    CachedGameMode.IsValid() ? CachedGameMode.Get() : World->GetAuthGameMode<AMurimGameMode>();
				if (GM && GM->GetGhostCamera())
				{
					ReticlePromptWidget->SetGhostCamera(GM->GetGhostCamera());
				}
			}
		}
	}
	return ReticlePromptWidget;
}

UMurimPauseMenuWidget* UMurimUISubsystem::GetPauseMenuWidget()
{
	if (!PauseMenuWidget)
	{
		if (UWorld* World = GetWorld())
		{
			PauseMenuWidget = CreateWidget<UMurimPauseMenuWidget>(World);
			InitializeWidgetInstance(PauseMenuWidget, 30, true);
		}
	}
	return PauseMenuWidget;
}

UMurimPassTimeModalWidget* UMurimUISubsystem::GetPassTimeModalWidget()
{
	if (!PassTimeModalWidget)
	{
		if (UWorld* World = GetWorld())
		{
			PassTimeModalWidget = CreateWidget<UMurimPassTimeModalWidget>(World);
			InitializeWidgetInstance(PassTimeModalWidget, 35, true);
		}
	}
	return PassTimeModalWidget;
}

UMurimSettingsModalWidget* UMurimUISubsystem::GetSettingsModalWidget()
{
	if (!SettingsModalWidget)
	{
		if (UWorld* World = GetWorld())
		{
			SettingsModalWidget = CreateWidget<UMurimSettingsModalWidget>(World);
			InitializeWidgetInstance(SettingsModalWidget, 40, true);
		}
	}
	return SettingsModalWidget;
}

UMurimBaseWidget* UMurimUISubsystem::EnsureInkFadeVeilWidget()
{
	if (!InkFadeVeilWidget)
	{
		if (UWorld* World = GetWorld())
		{
			InkFadeVeilWidget = CreateWidget<UMurimInkFadeVeilWidget>(World);
			InitializeWidgetInstance(InkFadeVeilWidget, 250, true);
		}
	}
	return InkFadeVeilWidget;
}

void UMurimUISubsystem::EnsureWidgetsForSessionState(EMurimGameSessionState State)
{
	switch (State)
	{
	case EMurimGameSessionState::LiveCity:
		GetHudBarWidget();
		GetCompassWidget();
		GetReticlePromptWidget();
		break;
	case EMurimGameSessionState::PauseMenu:
		GetPauseMenuWidget();
		break;
	case EMurimGameSessionState::PassTimeModal:
		GetPassTimeModalWidget();
		break;
	case EMurimGameSessionState::SettingsModal:
		GetSettingsModalWidget();
		break;
	case EMurimGameSessionState::TitleScreen:
	default:
		break;
	}
}

void UMurimUISubsystem::AddWidgetToViewportIfAvailable(UUserWidget* Widget, int32 ZOrder)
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
			SessionChangedHandle =
			    GM->OnSessionStateChanged().AddUObject(this, &UMurimUISubsystem::HandleSessionStateChanged);
		}
		if (!HudVisChangedHandle.IsValid())
		{
			HudVisChangedHandle =
			    GM->OnHudVisibilityChanged().AddUObject(this, &UMurimUISubsystem::HandleHudVisibilityChanged);
		}
		if (!PassTimeFadeHandle.IsValid())
		{
			PassTimeFadeHandle =
			    GM->OnPassTimeFadeRequested().AddUObject(this, &UMurimUISubsystem::HandlePassTimeFadeRequested);
		}
		CachedSessionState = GM->GetSessionState();
		bCachedHudHidden = GM->IsHudHidden();
		if (CompassWidget)
		{
			CompassWidget->SetGhostCamera(GM->GetGhostCamera());
		}
		if (ReticlePromptWidget)
		{
			ReticlePromptWidget->SetGhostCamera(GM->GetGhostCamera());
		}
	}
	BindAuxiliarySubsystems(World);
}

void UMurimUISubsystem::BindAuxiliarySubsystems(UWorld& World)
{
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
			Hooks->SetUiHookHandler(
			    FMurimPlaytestUiHook::CreateUObject(this, &UMurimUISubsystem::HandlePlaytestUiStep));
		}
	}
#endif
}

void UMurimUISubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (FadePhase == EInkFadePhase::Idle || !StyleHelper)
	{
		return;
	}

	const FMurimUIThemeConfig& Theme = StyleHelper->GetTheme();
	FadeElapsedSec += FMath::Max(0.0f, DeltaTime);

	if (FadePhase == EInkFadePhase::FadeOut)
	{
		const float Dur = FMath::Max(0.05f, Theme.PassTimeFadeOutSec);
		InkFadeAlpha = FMath::Clamp(FadeElapsedSec / Dur, 0.0f, 1.0f);
		UpdateInkFadeVisual();
		if (FadeElapsedSec >= Dur)
		{
			if (AMurimGameMode* GM = CachedGameMode.Get())
			{
				GM->CommitPassTimeJump(PendingFadePreset, PendingFadeCustomHours);
			}
			FadePhase = EInkFadePhase::FadeIn;
			FadeElapsedSec = 0.0f;
			InkFadeAlpha = 1.0f;
			UpdateInkFadeVisual();
		}
		return;
	}

	const float InDur = FMath::Max(0.05f, Theme.PassTimeFadeInSec);
	InkFadeAlpha = 1.0f - FMath::Clamp(FadeElapsedSec / InDur, 0.0f, 1.0f);
	UpdateInkFadeVisual();
	if (FadeElapsedSec >= InDur)
	{
		FadePhase = EInkFadePhase::Idle;
		FadeElapsedSec = 0.0f;
		InkFadeAlpha = 0.0f;
		UpdateInkFadeVisual();
	}
}

void UMurimUISubsystem::HandlePassTimeFadeRequested(EMurimPassTimePreset Preset, int32 CustomHours)
{
	PendingFadePreset = Preset;
	PendingFadeCustomHours = CustomHours;
	FadePhase = EInkFadePhase::FadeOut;
	FadeElapsedSec = 0.0f;
	InkFadeAlpha = 0.0f;
	EnsureInkFadeVeilWidget();
	if (PassTimeModalWidget)
	{
		PassTimeModalWidget->SetVisibility(ESlateVisibility::Collapsed);
	}
	UpdateInkFadeVisual();
}

void UMurimUISubsystem::UpdateInkFadeVisual()
{
	if (!InkFadeVeilWidget)
	{
		return;
	}
	InkFadeVeilWidget->SetRenderOpacity(InkFadeAlpha);
	InkFadeVeilWidget->SetColorAndOpacity(FLinearColor(0.015f, 0.013f, 0.011f, InkFadeAlpha));
	InkFadeVeilWidget->SetVisibility((FadePhase != EInkFadePhase::Idle || InkFadeAlpha > 0.001f)
	                                     ? ESlateVisibility::HitTestInvisible
										 : ESlateVisibility::Collapsed);
}

void UMurimUISubsystem::HandleSessionStateChanged(EMurimGameSessionState NewState)
{
	const EMurimGameSessionState PrevState = CachedSessionState;
	const bool bPrevHudHidden = bCachedHudHidden;
	CachedSessionState = NewState;
	EnsureWidgetsForSessionState(NewState);
	if (AMurimGameMode* GM = CachedGameMode.Get())
	{
		bCachedHudHidden = GM->IsHudHidden();
		if (AMurimGhostCamera* GhostCamera = GM->GetGhostCamera())
		{
			if (CompassWidget)
			{
				CompassWidget->SetGhostCamera(GhostCamera);
			}
			if (ReticlePromptWidget)
			{
				ReticlePromptWidget->SetGhostCamera(GhostCamera);
			}
		}
	}
	if (NewState == EMurimGameSessionState::SettingsModal && SettingsModalWidget)
	{
		SettingsModalWidget->RefreshFromSettings();
	}
	if (NewState == EMurimGameSessionState::PassTimeModal && PassTimeModalWidget)
	{
		PassTimeModalWidget->RefreshFromTimeWeather();
	}
#if !UE_BUILD_SHIPPING
	if (NewState == EMurimGameSessionState::LiveCity)
	{
		bCursorPreviewVisible = false;
		SetWidgetShown(CursorPreviewWidget, false, ESlateVisibility::HitTestInvisible);
	}
#endif
	// Skip duplicate visibility pass on boot when EnsureUiInitialized() already displayed the Title Screen.
	const bool bHasOtherWidgets = (HudBarWidget != nullptr) || (PauseMenuWidget != nullptr) ||
	                              (PassTimeModalWidget != nullptr) || (SettingsModalWidget != nullptr);
	if (!bUiInitialized || !IsTitleOnlyVisibilityAlreadyActive(PrevState, NewState, bCachedHudHidden == bPrevHudHidden,
	                                                           TitleScreenWidget, bHasOtherWidgets))
	{
		RefreshAllWidgetVisibility();
	}
}

void UMurimUISubsystem::HandleHudVisibilityChanged(bool bInHidden)
{
	bCachedHudHidden = bInHidden;
	if (!bInHidden)
	{
		EnsureWidgetsForSessionState(CachedSessionState);
	}
	RefreshAllWidgetVisibility();
}

void UMurimUISubsystem::RefreshAllWidgetVisibility()
{
	const EMurimGameSessionState State = CachedSessionState;
	const EMurimModalCaller Caller =
	    CachedGameMode.IsValid() ? CachedGameMode->GetSettingsCaller() : EMurimModalCaller::None;
	const bool bShowHudInState =
	    (State == EMurimGameSessionState::LiveCity || State == EMurimGameSessionState::PauseMenu ||
		 State == EMurimGameSessionState::PassTimeModal ||
		 (State == EMurimGameSessionState::SettingsModal && Caller == EMurimModalCaller::PauseMenu));
	const bool bShowHud = bShowHudInState && !bCachedHudHidden;

	SetWidgetShown(TitleScreenWidget, State == EMurimGameSessionState::TitleScreen, ESlateVisibility::Visible);
	SetWidgetShown(HudBarWidget, bShowHud, ESlateVisibility::SelfHitTestInvisible);
	SetWidgetShown(CompassWidget, bShowHud, ESlateVisibility::SelfHitTestInvisible);
	SetWidgetShown(ReticlePromptWidget, (State == EMurimGameSessionState::LiveCity) && !bCachedHudHidden,
	               ESlateVisibility::SelfHitTestInvisible);
	SetWidgetShown(PauseMenuWidget, State == EMurimGameSessionState::PauseMenu, ESlateVisibility::Visible);
	SetWidgetShown(PassTimeModalWidget,
	               (State == EMurimGameSessionState::PassTimeModal) && FadePhase == EInkFadePhase::Idle,
	               ESlateVisibility::Visible);
	SetWidgetShown(SettingsModalWidget, State == EMurimGameSessionState::SettingsModal, ESlateVisibility::Visible);

	if (bShowHud && HudBarWidget)
	{
		HudBarWidget->SyncPlayerHud();
		HudBarWidget->RefreshFromTimeWeather();
	}
	if (bShowHud && CompassWidget)
	{
		CompassWidget->SyncFromWorld();
	}
	if (State == EMurimGameSessionState::LiveCity && ReticlePromptWidget)
	{
		ReticlePromptWidget->SyncFromWorld();
	}
}

bool UMurimUISubsystem::IsHudActuallyVisible() const
{
	return HudBarWidget && HudBarWidget->GetVisibility() != ESlateVisibility::Collapsed && CompassWidget &&
	       CompassWidget->GetVisibility() != ESlateVisibility::Collapsed;
}

#if !UE_BUILD_SHIPPING
namespace
{
bool TryParseSettingsTabName(const FString& Raw, EMurimSettingsTab& OutTab)
{
	if (Raw.Equals(TEXT("Display"), ESearchCase::IgnoreCase))
	{
		OutTab = EMurimSettingsTab::Display;
		return true;
	}
	if (Raw.Equals(TEXT("Graphics"), ESearchCase::IgnoreCase))
	{
		OutTab = EMurimSettingsTab::Graphics;
		return true;
	}
	if (Raw.Equals(TEXT("Camera"), ESearchCase::IgnoreCase))
	{
		OutTab = EMurimSettingsTab::Camera;
		return true;
	}
	if (Raw.Equals(TEXT("Controls"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("ControlsReference"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("Controls Reference"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("Controls_Reference"), ESearchCase::IgnoreCase))
	{
		OutTab = EMurimSettingsTab::ControlsReference;
		return true;
	}
	return false;
}

bool TryParseControlStateName(const FString& Raw, EMurimControlState& OutState)
{
	if (Raw.Equals(TEXT("Idle"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Idle;
		return true;
	}
	if (Raw.Equals(TEXT("Hover"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Hover;
		return true;
	}
	if (Raw.Equals(TEXT("Pressed"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Pressed;
		return true;
	}
	if (Raw.Equals(TEXT("Selected"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Selected;
		return true;
	}
	if (Raw.Equals(TEXT("Disabled"), ESearchCase::IgnoreCase))
	{
		OutState = EMurimControlState::Disabled;
		return true;
	}
	return false;
}

bool TryParseControlTypeName(const FString& Raw, EMurimControlType& OutType)
{
	if (Raw.Equals(TEXT("ActionButton"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("action_button"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::ActionButton;
		return true;
	}
	if (Raw.Equals(TEXT("PassTimePreset"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("pass_time_preset"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::PassTimePreset;
		return true;
	}
	if (Raw.Equals(TEXT("TabButton"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("tab_button"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::TabButton;
		return true;
	}
	if (Raw.Equals(TEXT("CheckboxToggle"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("checkbox_toggle"), ESearchCase::IgnoreCase) ||
	    Raw.Equals(TEXT("checkbox"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::CheckboxToggle;
		return true;
	}
	if (Raw.Equals(TEXT("Dropdown"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::Dropdown;
		return true;
	}
	if (Raw.Equals(TEXT("Slider"), ESearchCase::IgnoreCase))
	{
		OutType = EMurimControlType::Slider;
		return true;
	}
	return false;
}

bool TryParsePassTimePresetName(const FString& Raw, EMurimPassTimePreset& OutPreset)
{
	if (Raw.Equals(TEXT("CustomHours"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::CustomHours;
		return true;
	}
	if (Raw.Equals(TEXT("NextDawn"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::NextDawn;
		return true;
	}
	if (Raw.Equals(TEXT("NextDay"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::NextDay;
		return true;
	}
	if (Raw.Equals(TEXT("NextDusk"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::NextDusk;
		return true;
	}
	if (Raw.Equals(TEXT("NextNight"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::NextNight;
		return true;
	}
	if (Raw.Equals(TEXT("PlusOneDay"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::PlusOneDay;
		return true;
	}
	if (Raw.Equals(TEXT("NextSeason"), ESearchCase::IgnoreCase))
	{
		OutPreset = EMurimPassTimePreset::NextSeason;
		return true;
	}
	return false;
}
} // namespace

EMurimControlState UMurimUISubsystem::GetPreviewedControlState(EMurimControlType ControlType) const
{
	const int32 Idx = FMath::Clamp(static_cast<int32>(ControlType), 0, 5);
	return PreviewedControlStates[Idx];
}

bool UMurimUISubsystem::HandlePlaytestCursorPreview(const FMurimPlaytestStep& Step)
{
	const FString RawCursor = !Step.CursorState.IsEmpty() ? Step.CursorState : Step.Target;
	if (RawCursor.Equals(TEXT("hide"), ESearchCase::IgnoreCase) ||
	    RawCursor.Equals(TEXT("none"), ESearchCase::IgnoreCase) ||
	    RawCursor.Equals(TEXT("off"), ESearchCase::IgnoreCase))
	{
		bCursorPreviewVisible = false;
		if (CursorPreviewWidget)
		{
			CursorPreviewWidget->SetVisibility(ESlateVisibility::Collapsed);
		}
		return true;
	}

	PreviewCursorState = EMurimCursorVisualState::Default;
	bCursorPreviewVisible = true;
	if (CursorWidget)
	{
		CursorWidget->SetCursorState(PreviewCursorState);
	}
	if (UWorld* World = GetWorld())
	{
		if (!CursorPreviewWidget)
		{
			CursorPreviewWidget = CreateWidget<UMurimCursorWidget>(World);
			if (CursorPreviewWidget)
			{
				CursorPreviewWidget->SetStyleHelper(StyleHelper);
				CursorPreviewWidget->EnsureWidgetTreeBuilt();
			}
		}
		if (CursorPreviewWidget)
		{
			AddWidgetToViewportIfAvailable(CursorPreviewWidget, 200);
			CursorPreviewWidget->SetCursorState(PreviewCursorState);
			CursorPreviewWidget->SetVisibility(ESlateVisibility::HitTestInvisible);
			const FVector2D PosPx(Step.X > 0.0 ? Step.X : 640.0, Step.Y > 0.0 ? Step.Y : 360.0);
			CursorPreviewWidget->SetPositionInViewport(PosPx, true);
		}
	}
	return true;
}

void UMurimUISubsystem::ApplyPlaytestControlPreviewState(EMurimControlType CtrlType, EMurimControlState State)
{
	PreviewedControlStates[FMath::Clamp(static_cast<int32>(CtrlType), 0, 5)] = State;
	if (CtrlType == EMurimControlType::ActionButton)
	{
		if (TitleScreenWidget)
		{
			TitleScreenWidget->SetPlaytestActionPreviewState(State);
		}
		if (PauseMenuWidget)
		{
			PauseMenuWidget->SetPlaytestActionPreviewState(State);
		}
		if (SettingsModalWidget)
		{
			SettingsModalWidget->SetPlaytestControlPreviewState(CtrlType, State);
		}
		if (PassTimeModalWidget)
		{
			PassTimeModalWidget->SetPlaytestControlPreviewState(CtrlType, State);
		}
		return;
	}
	if (CtrlType == EMurimControlType::PassTimePreset && PassTimeModalWidget)
	{
		PassTimeModalWidget->SetPlaytestControlPreviewState(CtrlType, State);
		return;
	}
	if (SettingsModalWidget)
	{
		SettingsModalWidget->SetPlaytestControlPreviewState(CtrlType, State);
	}
}

bool UMurimUISubsystem::HandlePlaytestControlPreview(const FMurimPlaytestStep& Step)
{
	FString TypeStr = !Step.ControlType.IsEmpty() ? Step.ControlType : Step.Target;
	FString StateStr = !Step.StateName.IsEmpty() ? Step.StateName : Step.OutputName;
	if (StateStr.IsEmpty() && TypeStr.Contains(TEXT(":")))
	{
		TypeStr.Split(TEXT(":"), &TypeStr, &StateStr);
	}
	EMurimControlState ParsedState = EMurimControlState::Idle;
	if (!TryParseControlStateName(StateStr, ParsedState))
	{
		return false;
	}
	if (TypeStr.Equals(TEXT("all"), ESearchCase::IgnoreCase))
	{
		for (int32 Idx = 0; Idx < 6; ++Idx)
		{
			ApplyPlaytestControlPreviewState(static_cast<EMurimControlType>(Idx), ParsedState);
		}
		return true;
	}
	EMurimControlType ParsedType = EMurimControlType::ActionButton;
	if (!TryParseControlTypeName(TypeStr, ParsedType))
	{
		return false;
	}
	ApplyPlaytestControlPreviewState(ParsedType, ParsedState);
	return true;
}

bool UMurimUISubsystem::HandlePlaytestGraphicsPresetStep(const FMurimPlaytestStep& Step)
{
	if (!CachedGameMode.IsValid() ||
	    CachedGameMode->GetSessionState() != EMurimGameSessionState::SettingsModal)
	{
		return false;
	}
	UMurimSettingsModalWidget* Settings = GetSettingsModalWidget();
	if (!Settings)
	{
		return false;
	}
	struct FPresetEntry
	{
		const TCHAR* Name;
		EMurimGraphicsQualityPreset Preset;
	};
	static const FPresetEntry Presets[] = {{TEXT("Low"), EMurimGraphicsQualityPreset::Low},
	                                       {TEXT("Medium"), EMurimGraphicsQualityPreset::Medium},
	                                       {TEXT("High"), EMurimGraphicsQualityPreset::High},
	                                       {TEXT("Epic"), EMurimGraphicsQualityPreset::Epic},
	                                       {TEXT("Cinematic"), EMurimGraphicsQualityPreset::Cinematic}};
	for (const FPresetEntry& Entry : Presets)
	{
		if (Step.Target.Equals(Entry.Name, ESearchCase::IgnoreCase))
		{
			SettingsModalWidget->SetPendingGraphicsPreset(Entry.Preset);
			break;
		}
	}
	if (Step.bHasRenderScale)
	{
		SettingsModalWidget->SetPendingRenderScalePct(Step.RenderScalePct);
	}
	if (Step.bHasSharpness)
	{
		SettingsModalWidget->SetPendingUpscalerSharpness(Step.Sharpness);
	}
	if (Step.bFlag)
	{
		SettingsModalWidget->ClickApplyDisplay();
	}
	return true;
}

namespace
{
bool IsPlaytestSettingsOp(const FString& Op)
{
	static const TCHAR* const SettingsOps[] = {
	    TEXT("ui_select_settings_tab"), TEXT("ui_close_settings"),    TEXT("ui_set_window_mode"),
	    TEXT("ui_set_resolution"),      TEXT("ui_set_vsync"),         TEXT("ui_set_invert_look_y"),
	    TEXT("ui_set_sensitivity"),     TEXT("ui_set_base_flight_speed"),
	};
	for (const TCHAR* Candidate : SettingsOps)
	{
		if (Op == Candidate)
		{
			return true;
		}
	}
	return false;
}
} // namespace

bool UMurimUISubsystem::HandlePlaytestSettingsStep(const FMurimPlaytestStep& Step)
{
	if (Step.Op == TEXT("ui_set_graphics_preset"))
	{
		return HandlePlaytestGraphicsPresetStep(Step);
	}
	if (!IsPlaytestSettingsOp(Step.Op))
	{
		return false;
	}
	UMurimSettingsModalWidget* Settings = GetSettingsModalWidget();
	if (!Settings)
	{
		return false;
	}
	if (Step.Op == TEXT("ui_select_settings_tab"))
	{
		EMurimSettingsTab ParsedTab = EMurimSettingsTab::Display;
		if (!TryParseSettingsTabName(!Step.TabName.IsEmpty() ? Step.TabName : Step.Target, ParsedTab))
		{
			return false;
		}
		Settings->SelectTab(ParsedTab);
	}
	else if (Step.Op == TEXT("ui_close_settings"))
	{
		Settings->ClickBack();
	}
	else if (Step.Op == TEXT("ui_set_window_mode"))
	{
		Settings->SetPendingWindowMode(static_cast<EMurimWindowModeOption>(FMath::Clamp(Step.Speed, 0, 2)));
	}
	else if (Step.Op == TEXT("ui_set_resolution"))
	{
		Settings->SetPendingResolution(Step.Width, Step.Height);
	}
	else if (Step.Op == TEXT("ui_set_vsync"))
	{
		Settings->SetPendingVSync(Step.bFlag);
	}
	else if (Step.Op == TEXT("ui_set_invert_look_y"))
	{
		Settings->SetInvertLookY(Step.bFlag);
	}
	else if (Step.Op == TEXT("ui_set_sensitivity"))
	{
		Settings->SetMouseLookSensitivity(Step.Sensitivity);
	}
	else if (Step.Op == TEXT("ui_set_base_flight_speed"))
	{
		Settings->SetBaseFlightSpeedCmPerSec(Step.FlightSpeedCmPerSec);
	}
	else
	{
		return false;
	}
	return true;
}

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
	if (Step.Op == TEXT("ui_open_pass_time"))
	{
		if (AMurimGameMode* GM = CachedGameMode.Get())
		{
			GM->OpenPassTimeModal();
		}
		return true;
	}
	if (Step.Op == TEXT("ui_select_pass_time"))
	{
		UMurimPassTimeModalWidget* PassTime = GetPassTimeModalWidget();
		EMurimPassTimePreset Preset = EMurimPassTimePreset::NextDawn;
		if (!PassTime || !TryParsePassTimePresetName(Step.Target, Preset))
		{
			return false;
		}
		if (Preset == EMurimPassTimePreset::CustomHours)
		{
			PassTime->SelectCustomHours(Step.Speed > 0 ? Step.Speed : 1);
		}
		else
		{
			PassTime->SelectPreset(Preset);
		}
		return true;
	}
	if (Step.Op == TEXT("ui_show_cursor_preview"))
	{
		return HandlePlaytestCursorPreview(Step);
	}
	if (Step.Op == TEXT("ui_set_control_preview_state"))
	{
		return HandlePlaytestControlPreview(Step);
	}
	return HandlePlaytestSettingsStep(Step);
}

bool UMurimUISubsystem::HandlePlaytestUiClick(const FString& Target)
{
	auto ClickIf = [](auto* Widget, auto MemberFn) -> bool
	{
		if (!Widget)
		{
			return false;
		}
		(Widget->*MemberFn)();
		return true;
	};
	if (Target == TEXT("start"))
	{
		return ClickIf(TitleScreenWidget.Get(), &UMurimTitleScreenWidget::ClickStart);
	}
	if (Target == TEXT("title_settings"))
	{
		return ClickIf(TitleScreenWidget.Get(), &UMurimTitleScreenWidget::ClickSettings);
	}
	if (Target == TEXT("title_quit"))
	{
		return ClickIf(TitleScreenWidget.Get(), &UMurimTitleScreenWidget::ClickQuit);
	}
	if (Target == TEXT("resume"))
	{
		return ClickIf(GetPauseMenuWidget(), &UMurimPauseMenuWidget::ClickResume);
	}
	if (Target == TEXT("pause_settings"))
	{
		return ClickIf(GetPauseMenuWidget(), &UMurimPauseMenuWidget::ClickSettings);
	}
	if (Target == TEXT("return_to_title"))
	{
		return ClickIf(GetPauseMenuWidget(), &UMurimPauseMenuWidget::ClickReturnToTitle);
	}
	if (Target == TEXT("pause_quit"))
	{
		return ClickIf(GetPauseMenuWidget(), &UMurimPauseMenuWidget::ClickQuit);
	}
	if (Target == TEXT("pass_time_confirm"))
	{
		return ClickIf(GetPassTimeModalWidget(), &UMurimPassTimeModalWidget::ClickConfirm);
	}
	if (Target == TEXT("pass_time_cancel"))
	{
		return ClickIf(GetPassTimeModalWidget(), &UMurimPassTimeModalWidget::ClickCancel);
	}
	if (Target == TEXT("apply"))
	{
		return ClickIf(GetSettingsModalWidget(), &UMurimSettingsModalWidget::ClickApplyDisplay);
	}
	if (Target == TEXT("back"))
	{
		return ClickIf(GetSettingsModalWidget(), &UMurimSettingsModalWidget::ClickBack);
	}
	return false;
}

namespace
{
bool IsInteractPromptAssertTarget(const FString& Target)
{
	return Target == TEXT("door_prompt_visible") || Target == TEXT("interact_prompt_visible");
}
} // namespace

bool UMurimUISubsystem::HandlePlaytestAssertUi(const FMurimPlaytestStep& Step) const
{
	if (Step.Target == TEXT("hud_visible"))
	{
		return IsHudActuallyVisible() == Step.bFlag;
	}
	if (Step.Target == TEXT("reticle_visible"))
	{
		const bool bVisible = ReticlePromptWidget && ReticlePromptWidget->GetVisibility() != ESlateVisibility::Collapsed;
		return bVisible == Step.bFlag;
	}
	if (IsInteractPromptAssertTarget(Step.Target))
	{
		const bool bHasTarget = ReticlePromptWidget && ReticlePromptWidget->HasActiveDoorTarget();
		return bHasTarget == Step.bFlag;
	}
	if (Step.Target == TEXT("apply_enabled") && SettingsModalWidget)
	{
		return SettingsModalWidget->IsApplyButtonEnabled() == Step.bFlag;
	}
	if (Step.Target == TEXT("resolution_enabled") && SettingsModalWidget)
	{
		return SettingsModalWidget->IsResolutionDropdownEnabled() == Step.bFlag;
	}
	if (Step.Target == TEXT("settings_tab") && SettingsModalWidget)
	{
		EMurimSettingsTab ExpectedTab = EMurimSettingsTab::Display;
		const FString RawTab = !Step.TabName.IsEmpty() ? Step.TabName : Step.OutputName;
		if (TryParseSettingsTabName(RawTab, ExpectedTab))
		{
			return SettingsModalWidget->GetActiveTab() == ExpectedTab;
		}
		return static_cast<int32>(SettingsModalWidget->GetActiveTab()) == Step.Speed;
	}
	if (Step.Target == TEXT("cursor_preview"))
	{
		return bCursorPreviewVisible == Step.bFlag;
	}
	return false;
}
#endif
