#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "UI/MurimUITypes.h"
#include "MurimUISubsystem.generated.h"

class AMurimGameMode;
class UBorder;
class UMurimBaseWidget;
class UMurimCompassWidget;
class UMurimCursorWidget;
class UMurimHudBarWidget;
class UMurimPassTimeModalWidget;
class UMurimPauseMenuWidget;
class UMurimPlaytestHookSubsystem;
class UMurimReticlePromptWidget;
class UMurimSettingsModalWidget;
class UMurimTitleScreenWidget;
class UMurimUIStyleHelper;
class UUserWidget;
struct FMurimPlaytestStep;

/**
 * WorldSubsystem owning the C++ UMG ink-and-paper UI hierarchy, session-state visibility
 * routing, F10 HUD hide/restore preservation, Pass Time ink-fade transition (0.50 s),
 * and non-Shipping playtest UI hooks.
 */
UCLASS()
class MURIMGAME_API UMurimUISubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickable() const override;
	virtual bool IsTickableWhenPaused() const override
	{
		return true;
	}

	/** Idempotent setup helper safe for headless automation tests and live worlds. */
	void EnsureUiInitialized();

	UMurimUIStyleHelper* GetStyleHelper() const
	{
		return StyleHelper;
	}
	UMurimTitleScreenWidget* GetTitleScreenWidget() const
	{
		return TitleScreenWidget;
	}
	UMurimHudBarWidget* GetHudBarWidget();
	const UMurimHudBarWidget* GetHudBarWidget() const
	{
		return HudBarWidget;
	}
	UMurimCompassWidget* GetCompassWidget();
	const UMurimCompassWidget* GetCompassWidget() const
	{
		return CompassWidget;
	}
	UMurimReticlePromptWidget* GetReticlePromptWidget();
	const UMurimReticlePromptWidget* GetReticlePromptWidget() const
	{
		return ReticlePromptWidget;
	}
	UMurimPauseMenuWidget* GetPauseMenuWidget();
	const UMurimPauseMenuWidget* GetPauseMenuWidget() const
	{
		return PauseMenuWidget;
	}
	UMurimPassTimeModalWidget* GetPassTimeModalWidget();
	const UMurimPassTimeModalWidget* GetPassTimeModalWidget() const
	{
		return PassTimeModalWidget;
	}
	UMurimSettingsModalWidget* GetSettingsModalWidget();
	const UMurimSettingsModalWidget* GetSettingsModalWidget() const
	{
		return SettingsModalWidget;
	}
	UMurimCursorWidget* GetCursorWidget() const
	{
		return CursorWidget;
	}

	bool IsHudActuallyVisible() const;
	bool IsPassTimeFadeActive() const
	{
		return FadePhase != EInkFadePhase::Idle;
	}
	float GetCurrentInkFadeAlpha() const
	{
		return InkFadeAlpha;
	}

#if !UE_BUILD_SHIPPING
	bool HandlePlaytestUiStep(const FMurimPlaytestStep& Step);
	bool HandlePlaytestCursorPreview(const FMurimPlaytestStep& Step);
	bool HandlePlaytestControlPreview(const FMurimPlaytestStep& Step);
	void ApplyPlaytestControlPreviewState(EMurimControlType CtrlType, EMurimControlState State);
	bool HandlePlaytestSettingsStep(const FMurimPlaytestStep& Step);
	bool HandlePlaytestGraphicsPresetStep(const FMurimPlaytestStep& Step);
	bool HandlePlaytestUiClick(const FString& Target);
	bool HandlePlaytestAssertUi(const FMurimPlaytestStep& Step) const;
	EMurimControlState GetPreviewedControlState(EMurimControlType ControlType) const;
	EMurimCursorVisualState GetPreviewedCursorState() const
	{
		return PreviewCursorState;
	}
	bool IsCursorPreviewVisible() const
	{
		return bCursorPreviewVisible;
	}
	UMurimCursorWidget* GetCursorPreviewWidget() const
	{
		return CursorPreviewWidget;
	}
#endif

private:
	enum class EInkFadePhase : uint8
	{
		Idle = 0,
		FadeOut = 1,
		FadeIn = 2
	};

	void CreateWidgetsIfNeeded(UWorld& World);
	void InitializeWidgetInstance(UMurimBaseWidget* Widget, int32 ZOrder, bool bStartCollapsed);
	UMurimBaseWidget* EnsureInkFadeVeilWidget();
	void EnsureWidgetsForSessionState(EMurimGameSessionState State);
	void BindWorldDelegates(UWorld& World);
	void BindAuxiliarySubsystems(UWorld& World);
	void RefreshAllWidgetVisibility();
	void AddWidgetToViewportIfAvailable(UUserWidget* Widget, int32 ZOrder);

	void HandleSessionStateChanged(EMurimGameSessionState NewState);
	void HandleHudVisibilityChanged(bool bInHidden);
	void HandlePassTimeFadeRequested(EMurimPassTimePreset Preset, int32 CustomHours);
	void UpdateInkFadeVisual();

	UPROPERTY(Transient)
	TObjectPtr<UMurimUIStyleHelper> StyleHelper = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimTitleScreenWidget> TitleScreenWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimHudBarWidget> HudBarWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimCompassWidget> CompassWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimReticlePromptWidget> ReticlePromptWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimPauseMenuWidget> PauseMenuWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimPassTimeModalWidget> PassTimeModalWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimSettingsModalWidget> SettingsModalWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimCursorWidget> CursorWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimCursorWidget> CursorPreviewWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimBaseWidget> InkFadeVeilWidget = nullptr;

	TWeakObjectPtr<AMurimGameMode> CachedGameMode;
	TWeakObjectPtr<UMurimPlaytestHookSubsystem> CachedPlaytestHooks;
	FDelegateHandle SessionChangedHandle;
	FDelegateHandle HudVisChangedHandle;
	FDelegateHandle PassTimeFadeHandle;

	EMurimGameSessionState CachedSessionState = EMurimGameSessionState::TitleScreen;
	bool bCachedHudHidden = false;
	bool bUiInitialized = false;

	EInkFadePhase FadePhase = EInkFadePhase::Idle;
	float FadeElapsedSec = 0.0f;
	float InkFadeAlpha = 0.0f;
	EMurimPassTimePreset PendingFadePreset = EMurimPassTimePreset::NextDawn;
	int32 PendingFadeCustomHours = 1;

	EMurimControlState PreviewedControlStates[6] = {EMurimControlState::Idle, EMurimControlState::Idle,
	                                                EMurimControlState::Idle, EMurimControlState::Idle,
	                                                EMurimControlState::Idle, EMurimControlState::Idle};
	EMurimCursorVisualState PreviewCursorState = EMurimCursorVisualState::Default;
	bool bCursorPreviewVisible = false;
};
