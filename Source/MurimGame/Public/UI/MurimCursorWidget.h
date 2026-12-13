#pragma once

#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUITypes.h"
#include "MurimCursorWidget.generated.h"

class AMurimPlayerController;
class UImage;

/**
 * Custom Dark Lacquer-Ink pointer cursor widget (ART-013):
 * Default pointer (64x64, hotspot 4,4).
 */
UCLASS()
class MURIMGAME_API UMurimCursorWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimCursorWidget(const FObjectInitializer& ObjectInitializer);

	void BindToPlayerController(AMurimPlayerController* InPC);
	void SetCursorState(EMurimCursorVisualState NewState);

	EMurimCursorVisualState GetCursorState() const { return CurrentCursorState; }
	FVector2D GetCurrentHotspotNormalized() const;
	FString GetCurrentTexturePath() const;

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;

private:
	UPROPERTY()
	TObjectPtr<UImage> CursorImage = nullptr;

	TWeakObjectPtr<AMurimPlayerController> CachedPC;
	EMurimCursorVisualState CurrentCursorState = EMurimCursorVisualState::Default;
};

/**
 * Concrete full-screen Dark Lacquer-Ink fade veil for Pass Time transitions (AC-016).
 */
UCLASS()
class MURIMGAME_API UMurimInkFadeVeilWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimInkFadeVeilWidget(const FObjectInitializer& ObjectInitializer);

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
};
