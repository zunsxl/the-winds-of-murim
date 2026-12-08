#pragma once

#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUITypes.h"
#include "MurimCursorWidget.generated.h"

class AMurimPlayerController;
class UImage;

/**
 * Custom 2-state ink-and-paper mouse cursor widget (ART-013):
 * Default (64x64, hotspot 4,4) and CameraDrag (64x64, hotspot 32,32).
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
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	void HandleCameraDragChanged(bool bDragActive);

	UPROPERTY()
	TObjectPtr<UImage> CursorImage = nullptr;

	TWeakObjectPtr<AMurimPlayerController> CachedPC;
	FDelegateHandle DragStateHandle;
	EMurimCursorVisualState CurrentCursorState = EMurimCursorVisualState::Default;
};
