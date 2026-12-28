#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "MurimReticlePromptWidget.generated.h"

class AMurimGameMode;
class AMurimGhostCamera;
class UBorder;
class UImage;
class UTextBlock;

/**
 * Center focus reticle & contextual [E] door prompt widget (ART-029, ART-014, AC-007, EC-11).
 * Switches reticle texture/shape between Idle and Targetable door states and shows [E] Open/Close Door.
 */
UCLASS()
class MURIMGAME_API UMurimReticlePromptWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimReticlePromptWidget(const FObjectInitializer& ObjectInitializer);

	void SetGhostCamera(AMurimGhostCamera* InGhostCamera);
	void SetDoorTargetInfo(const FMurimDoorTargetInfo& TargetInfo);
	void SyncFromWorld();

	bool HasActiveDoorTarget() const { return CurrentTargetInfo.bHasTarget; }
	FString GetPromptText() const;
	FString GetReticleTexturePath() const;

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void RefreshVisualState();
	AMurimGameMode* ResolveGameModeCached();
	void RefreshMark();

	UPROPERTY()
	TObjectPtr<UBorder> ReticleHalo = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> ReticleImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> ReticleFallbackSymbol = nullptr;

	UPROPERTY()
	TObjectPtr<UBorder> PromptFrameBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UBorder> KeycapBadgeBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> KeycapText = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> PromptVerbText = nullptr;

	TWeakObjectPtr<AMurimGameMode> CachedGameMode;
	TWeakObjectPtr<AMurimGhostCamera> CachedGhostCamera;
	bool bHeroView = false;
	FMurimDoorTargetInfo CurrentTargetInfo;
	bool bVisualStateInitialized = false;
};
