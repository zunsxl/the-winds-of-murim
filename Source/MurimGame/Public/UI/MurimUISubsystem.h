#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "MurimUISubsystem.generated.h"

class AMurimGameMode;
class UMurimBaseWidget;
class UMurimCompassWidget;
class UMurimCursorWidget;
class UMurimHudBarWidget;
class UMurimPauseMenuWidget;
class UMurimPlaytestHookSubsystem;
class UMurimSettingsModalWidget;
class UMurimTitleScreenWidget;
class UMurimUIStyleHelper;
struct FMurimPlaytestStep;

/**
 * WorldSubsystem owning the C++ UMG ink-and-paper UI hierarchy, session-state visibility
 * routing, F10 HUD hide/restore preservation, and non-Shipping playtest UI hooks.
 */
UCLASS()
class MURIMGAME_API UMurimUISubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;

	/** Idempotent setup helper safe for headless automation tests and live worlds. */
	void EnsureUiInitialized();

	UMurimUIStyleHelper* GetStyleHelper() const { return StyleHelper; }
	UMurimTitleScreenWidget* GetTitleScreenWidget() const { return TitleScreenWidget; }
	UMurimHudBarWidget* GetHudBarWidget() const { return HudBarWidget; }
	UMurimCompassWidget* GetCompassWidget() const { return CompassWidget; }
	UMurimPauseMenuWidget* GetPauseMenuWidget() const { return PauseMenuWidget; }
	UMurimSettingsModalWidget* GetSettingsModalWidget() const { return SettingsModalWidget; }
	UMurimCursorWidget* GetCursorWidget() const { return CursorWidget; }

	bool IsHudActuallyVisible() const;

private:
	void CreateWidgetsIfNeeded(UWorld& World);
	void BindWorldDelegates(UWorld& World);
	void RefreshAllWidgetVisibility();
	void AddWidgetToViewportIfAvailable(UMurimBaseWidget* Widget, int32 ZOrder);

	void HandleSessionStateChanged(EMurimGameSessionState NewState);
	void HandleHudVisibilityChanged(bool bInHidden);

#if !UE_BUILD_SHIPPING
	bool HandlePlaytestUiStep(const FMurimPlaytestStep& Step);
	bool HandlePlaytestUiClick(const FString& Target);
	bool HandlePlaytestAssertUi(const FMurimPlaytestStep& Step) const;
#endif

	UPROPERTY(Transient)
	TObjectPtr<UMurimUIStyleHelper> StyleHelper = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimTitleScreenWidget> TitleScreenWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimHudBarWidget> HudBarWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimCompassWidget> CompassWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimPauseMenuWidget> PauseMenuWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimSettingsModalWidget> SettingsModalWidget = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UMurimCursorWidget> CursorWidget = nullptr;

	TWeakObjectPtr<AMurimGameMode> CachedGameMode;
	TWeakObjectPtr<UMurimPlaytestHookSubsystem> CachedPlaytestHooks;
	FDelegateHandle SessionChangedHandle;
	FDelegateHandle HudVisChangedHandle;

	EMurimGameSessionState CachedSessionState = EMurimGameSessionState::TitleScreen;
	bool bCachedHudHidden = false;
	bool bUiInitialized = false;
};
