#include "UI/MurimBaseWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Engine/World.h"
#include "UI/MurimUIStyleHelper.h"

void UMurimBaseWidget::SetStyleHelper(UMurimUIStyleHelper* InStyleHelper)
{
	StyleHelper = InStyleHelper;
	if (bTreeBuilt)
	{
		ApplyThemeStyles();
	}
}

UMurimUIStyleHelper* UMurimBaseWidget::GetStyleHelper()
{
	if (!StyleHelper)
	{
		StyleHelper = NewObject<UMurimUIStyleHelper>(this);
		StyleHelper->LoadThemeConfig();
	}
	return StyleHelper;
}

void UMurimBaseWidget::EnsureWidgetTreeBuilt()
{
	if (!bTreeBuilt)
	{
		Initialize();
		BuildWidgetTreeIfNeeded();
	}
}

void UMurimBaseWidget::BuildWidgetTreeIfNeeded()
{
	if (WidgetTree && WidgetTree->RootWidget == nullptr)
	{
		GetStyleHelper();
		BuildWidgetTree();
		bTreeBuilt = true;
		ApplyThemeStyles();
	}
}

TSharedRef<SWidget> UMurimBaseWidget::RebuildWidget()
{
	BuildWidgetTreeIfNeeded();
	return Super::RebuildWidget();
}

void UMurimBaseWidget::NativeDestruct()
{
	if (bConsumesPointerForHud)
	{
		UMurimUIStyleHelper::NotifyPointerOverHud(GetWorld(), false);
	}
	Super::NativeDestruct();
}

FReply UMurimBaseWidget::HandleSimulatedMouseDown(const FPointerEvent& MouseEvent)
{
	return NativeOnMouseButtonDown(FGeometry(), MouseEvent);
}

FReply UMurimBaseWidget::HandleSimulatedMouseWheel(const FPointerEvent& MouseEvent)
{
	return NativeOnMouseWheel(FGeometry(), MouseEvent);
}

void UMurimBaseWidget::HandleSimulatedMouseEnter(const FPointerEvent& MouseEvent)
{
	NativeOnMouseEnter(FGeometry(), MouseEvent);
}

void UMurimBaseWidget::HandleSimulatedMouseLeave(const FPointerEvent& MouseEvent)
{
	NativeOnMouseLeave(MouseEvent);
}

FReply UMurimBaseWidget::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bConsumesPointerForHud || bConsumesModalPointer)
	{
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonDown(InGeometry, InMouseEvent);
}

FReply UMurimBaseWidget::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bConsumesPointerForHud || bConsumesModalPointer)
	{
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply UMurimBaseWidget::NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bConsumesPointerForHud || bConsumesModalPointer)
	{
		return FReply::Handled();
	}
	return Super::NativeOnMouseButtonDoubleClick(InGeometry, InMouseEvent);
}

FReply UMurimBaseWidget::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bConsumesPointerForHud || bConsumesModalPointer)
	{
		return FReply::Handled();
	}
	return Super::NativeOnMouseWheel(InGeometry, InMouseEvent);
}

void UMurimBaseWidget::NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	Super::NativeOnMouseEnter(InGeometry, InMouseEvent);
	if (bConsumesPointerForHud)
	{
		UMurimUIStyleHelper::NotifyPointerOverHud(GetWorld(), true);
	}
}

void UMurimBaseWidget::NativeOnMouseLeave(const FPointerEvent& InMouseEvent)
{
	if (bConsumesPointerForHud)
	{
		UMurimUIStyleHelper::NotifyPointerOverHud(GetWorld(), false);
	}
	Super::NativeOnMouseLeave(InMouseEvent);
}
