#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "MurimBaseWidget.generated.h"

class UMurimUIStyleHelper;

/**
 * Shared C++ UUserWidget base handling StyleHelper injection, programmatic WidgetTree
 * construction, and pointer event consumption (EC-4, AC-023).
 */
UCLASS(Abstract)
class MURIMGAME_API UMurimBaseWidget : public UUserWidget
{
	GENERATED_BODY()

public:
	void SetStyleHelper(UMurimUIStyleHelper* InStyleHelper);
	UMurimUIStyleHelper* GetStyleHelper();

	/** Ensures WidgetTree is built even in headless -nullrhi automation tests without a viewport. */
	void EnsureWidgetTreeBuilt();

	/** Public test/automation wrappers for pointer enter/leave/click/wheel simulation. */
	FReply HandleSimulatedMouseDown(const FPointerEvent& MouseEvent);
	FReply HandleSimulatedMouseWheel(const FPointerEvent& MouseEvent);
	void HandleSimulatedMouseEnter(const FPointerEvent& MouseEvent);
	void HandleSimulatedMouseLeave(const FPointerEvent& MouseEvent);

protected:
	void BuildWidgetTreeIfNeeded();
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void BuildWidgetTree() {}
	virtual void ApplyThemeStyles() {}
	virtual void NativeDestruct() override;

	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual void NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual void NativeOnMouseLeave(const FPointerEvent& InMouseEvent) override;

	UPROPERTY(Transient)
	TObjectPtr<UMurimUIStyleHelper> StyleHelper = nullptr;

	bool bConsumesPointerForHud = false;
	bool bConsumesModalPointer = false;
	bool bTreeBuilt = false;
};
