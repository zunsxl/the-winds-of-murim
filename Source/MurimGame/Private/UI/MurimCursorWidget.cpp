#include "UI/MurimCursorWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Border.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "UI/MurimUIStyleHelper.h"

UMurimCursorWidget::UMurimCursorWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::HitTestInvisible);
}

void UMurimCursorWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FVector2D SizePx = Helper->GetTheme().CursorSizePx;

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CursorSizer"));
	Sizer->SetWidthOverride(static_cast<float>(SizePx.X));
	Sizer->SetHeightOverride(static_cast<float>(SizePx.Y));
	WidgetTree->RootWidget = Sizer;

	CursorImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CursorImage"));
	CursorImage->SetVisibility(ESlateVisibility::HitTestInvisible);
	Sizer->AddChild(CursorImage);
}

void UMurimCursorWidget::ApplyThemeStyles()
{
	SetCursorState(CurrentCursorState);
}

void UMurimCursorWidget::BindToPlayerController(AMurimPlayerController* InPC)
{
	CachedPC = InPC;
	SetCursorState(EMurimCursorVisualState::Default);
}

void UMurimCursorWidget::SetCursorState(EMurimCursorVisualState NewState)
{
	CurrentCursorState = EMurimCursorVisualState::Default;
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	const FVector2D Hotspot = GetCurrentHotspotNormalized();

	if (CursorImage)
	{
		CursorImage->SetBrush(Helper->MakeImageBrush(Theme.CursorDefaultPath, Theme.CursorSizePx, Theme.BrightIvoryHighlight));
		CursorImage->SetRenderTranslation(
		    FVector2D(-Hotspot.X * Theme.CursorSizePx.X, -Hotspot.Y * Theme.CursorSizePx.Y));
	}
}

FVector2D UMurimCursorWidget::GetCurrentHotspotNormalized() const
{
	return const_cast<UMurimCursorWidget*>(this)->GetStyleHelper()->GetTheme().CursorDefaultHotspot;
}

FString UMurimCursorWidget::GetCurrentTexturePath() const
{
	return const_cast<UMurimCursorWidget*>(this)->GetStyleHelper()->GetTheme().CursorDefaultPath;
}

UMurimInkFadeVeilWidget::UMurimInkFadeVeilWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::Collapsed);
}

void UMurimInkFadeVeilWidget::BuildWidgetTree()
{
	UBorder* InkBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PassTimeInkFadeVeil"));
	InkBorder->SetBrushColor(FLinearColor(0.015f, 0.013f, 0.011f, 1.0f));
	WidgetTree->RootWidget = InkBorder;
}

void UMurimInkFadeVeilWidget::ApplyThemeStyles()
{
	if (UBorder* InkBorder = Cast<UBorder>(WidgetTree ? WidgetTree->RootWidget.Get() : nullptr))
	{
		const FMurimUIThemeConfig& Theme = GetStyleHelper()->GetTheme();
		InkBorder->SetBrushColor(FLinearColor(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 1.0f));
	}
}
