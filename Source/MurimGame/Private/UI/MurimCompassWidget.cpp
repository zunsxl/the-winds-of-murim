#include "UI/MurimCompassWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimGhostCamera.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "MurimCoreMath.h"
#include "UI/MurimUIStyleHelper.h"

namespace
{
constexpr float CompassPixelsPerDeg = 4.0f; // 360 deg = 1440 px strip; 8 cardinal/intercardinal steps = 180 px each
constexpr float CompassViewportWidthPx = 460.0f;

void PopulateCompassTicksStrip(UWidgetTree* WidgetTree, UMurimUIStyleHelper* Helper, const FMurimUIThemeConfig& Theme,
                               UHorizontalBox* Strip)
{
	static const TCHAR* StepLabels[8] = {
	    TEXT("N"), TEXT("NE"), TEXT("E"), TEXT("SE"), TEXT("S"), TEXT("SW"), TEXT("W"), TEXT("NW")};
	for (int32 Rep = 0; Rep < 3; ++Rep)
	{
		for (int32 Step = 0; Step < 8; ++Step)
		{
			USizeBox* CellSizer = WidgetTree->ConstructWidget<USizeBox>(
			    USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CompassCell_%d_%d"), Rep, Step)));
			CellSizer->SetWidthOverride(45.0f * CompassPixelsPerDeg);
			CellSizer->SetHeightOverride(28.0f);

			UTextBlock* TickTxt = Helper->ConstructStyledText(
			    WidgetTree, FName(*FString::Printf(TEXT("CompassTickTxt_%d_%d"), Rep, Step)),
			    StepLabels[Step], (Step % 2 == 0) ? Theme.BodyHudPt : Theme.BodySmallPt, Step == 0);
			const FLinearColor TickColor = (Step == 0)
			    ? Theme.CinnabarBrightRim
			    : ((Step % 2 == 0) ? Theme.BrightIvoryHighlight : Theme.BronzeGold);
			TickTxt->SetColorAndOpacity(FSlateColor(TickColor));
			TickTxt->SetJustification(ETextJustify::Center);

			if (USizeBoxSlot* CellSlot = Cast<USizeBoxSlot>(CellSizer->AddChild(TickTxt)))
			{
				CellSlot->SetHorizontalAlignment(HAlign_Center);
				CellSlot->SetVerticalAlignment(VAlign_Center);
			}
			if (UHorizontalBoxSlot* BoxSlot = Strip->AddChildToHorizontalBox(CellSizer))
			{
				BoxSlot->SetVerticalAlignment(VAlign_Center);
			}
		}
	}
}
} // namespace

UMurimCompassWidget::UMurimCompassWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
}

void UMurimCompassWidget::BuildRibbonInterior(USizeBox* RibbonSizer, UMurimUIStyleHelper* Helper,
                                                const FMurimUIThemeConfig& Theme)
{
	RibbonBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CompassRibbonFrame"));
	RibbonBorder->SetPadding(FMargin(12.0f, 6.0f));
	RibbonBorder->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	RibbonSizer->AddChild(RibbonBorder);

	TickClipOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("CompassClipOverlay"));
	TickClipOverlay->SetClipping(EWidgetClipping::ClipToBounds);
	RibbonBorder->SetContent(TickClipOverlay);

	RibbonTicksImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CompassTicksImage"));
	if (UOverlaySlot* TexSlot = TickClipOverlay->AddChildToOverlay(RibbonTicksImage))
	{
		TexSlot->SetHorizontalAlignment(HAlign_Center);
		TexSlot->SetVerticalAlignment(VAlign_Center);
	}

	FallbackTicksStrip =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("CompassFallbackTicksStrip"));
	PopulateCompassTicksStrip(WidgetTree, Helper, Theme, FallbackTicksStrip);
	if (UOverlaySlot* StripSlot = TickClipOverlay->AddChildToOverlay(FallbackTicksStrip))
	{
		StripSlot->SetHorizontalAlignment(HAlign_Center);
		StripSlot->SetVerticalAlignment(VAlign_Center);
	}

	CenterMarkImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("CompassCenterMark"));
	if (UOverlaySlot* MarkSlot = TickClipOverlay->AddChildToOverlay(CenterMarkImage))
	{
		MarkSlot->SetHorizontalAlignment(HAlign_Center);
		MarkSlot->SetVerticalAlignment(VAlign_Top);
	}
}

void UMurimCompassWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();

	UCanvasPanel* RootCanvas =
	    WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("CompassRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	UVerticalBox* RootStack =
	    WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("CompassRootStack"));
	if (UCanvasPanelSlot* StackSlot = RootCanvas->AddChildToCanvas(RootStack))
	{
		StackSlot->SetAnchors(FAnchors(0.5f, 0.015f, 0.5f, 0.015f));
		StackSlot->SetAlignment(FVector2D(0.5f, 0.0f));
		StackSlot->SetAutoSize(true);
	}

	USizeBox* RibbonSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CompassRibbonSizer"));
	RibbonSizer->SetWidthOverride(CompassViewportWidthPx + 24.0f);
	RibbonSizer->SetHeightOverride(44.0f);
	if (UVerticalBoxSlot* RibSlot = RootStack->AddChildToVerticalBox(RibbonSizer))
	{
		RibSlot->SetHorizontalAlignment(HAlign_Center);
	}
	BuildRibbonInterior(RibbonSizer, Helper, Theme);

	DistrictLabelText = Helper->ConstructStyledText(
	    WidgetTree, TEXT("CompassDistrictLabel"), CachedDistrictName, Theme.BodySmallPt, false);
	DistrictLabelText->SetJustification(ETextJustify::Center);
	DistrictLabelText->SetColorAndOpacity(FSlateColor(Theme.BronzeGoldHighlight));
	if (UVerticalBoxSlot* DistSlot = RootStack->AddChildToVerticalBox(DistrictLabelText))
	{
		DistSlot->SetHorizontalAlignment(HAlign_Center);
		DistSlot->SetPadding(FMargin(0.0f, 4.0f, 0.0f, 0.0f));
	}
}

void UMurimCompassWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (RibbonBorder)
	{
		RibbonBorder->SetBrush(Helper->MakeNineSliceBrush(
		    Theme.CompassRibbonFramePath, FMargin(0.08f, 0.24f), Theme.PanelSlate, Theme.BronzeGold, 1.5f));
	}
	const bool bHasTicksTex = Helper->ResolveTexture(Theme.CompassTicksPath) != nullptr;
	if (RibbonTicksImage)
	{
		RibbonTicksImage->SetBrush(
		    Helper->MakeImageBrush(Theme.CompassTicksPath, FVector2D(1024.0, 28.0), FLinearColor::White));
		RibbonTicksImage->SetVisibility(bHasTicksTex ? ESlateVisibility::SelfHitTestInvisible
		                                             : ESlateVisibility::Collapsed);
	}
	if (FallbackTicksStrip)
	{
		FallbackTicksStrip->SetVisibility(bHasTicksTex ? ESlateVisibility::Collapsed
		                                               : ESlateVisibility::SelfHitTestInvisible);
	}
	if (CenterMarkImage)
	{
		CenterMarkImage->SetBrush(Helper->MakeImageBrush(
		    Theme.CompassCenterMarkPath, FVector2D(14.0, 14.0), Theme.CinnabarBrightRim));
	}
	if (DistrictLabelText)
	{
		DistrictLabelText->SetColorAndOpacity(FSlateColor(Theme.BronzeGoldHighlight));
	}
	bSyncedOnce = false;
	SyncFromWorld();
}

void UMurimCompassWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (!CachedGhostCamera.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
			{
				CachedGhostCamera = GM->GetGhostCamera();
			}
		}
	}
	SyncFromWorld();
}

void UMurimCompassWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	SyncFromWorld();
}

void UMurimCompassWidget::SetGhostCamera(AMurimGhostCamera* InGhostCamera)
{
	CachedGhostCamera = InGhostCamera;
	SyncFromWorld();
}

void UMurimCompassWidget::UpdateFromCameraAndDistrict(float CameraYawDeg, const FString& InDistrictName)
{
	const float NextHeading =
	    static_cast<float>(MurimCoreMath::WrapAngle360(static_cast<double>(CameraYawDeg) + 90.0));
	// Map [0, 360) around center repeat band (center cell = S in middle repeat, N centered via signed [-180, 180])
	float SignedHeading = NextHeading;
	if (SignedHeading > 180.0f)
	{
		SignedHeading -= 360.0f;
	}
	// Strip middle repetition center aligns to S (+180 -> S), so offset by -(SignedHeading - 180)? Wait:
	// Strip cells: [0..7] Rep0, [8..15] Rep1 (Center between cell 11='SE' and 12='S' => cell 12='S' at +90 px? Better:
	// Shift by exact index: total 24 cells (24*180 = 4320 px), cell 0..7 + 8(N)..15 + 16..23 -> cell 12='S' starts at 2160
	// With HAlign_Center, cell 12's LEFT edge is at center (2160 px) and its CENTER (S=180 deg) is at +90 px right.
	// Wait: cell 8 ('N') center is at (8 * 180 + 90) = 1530 px, which relative to strip center (2160) is -630 px.
	// To bring N to 0 (SignedHeading == 0): translation = +630 px - SignedHeading * 4.0f!
	// Check: cell 12 ('S', +180 deg) -> +630 - 720 = -90 px, placing cell 12's center (+90 px) right at 0!
	const float NextTranslationPx = 630.0f - SignedHeading * CompassPixelsPerDeg;

	if (!bSyncedOnce || !FMath::IsNearlyEqual(HeadingFromNorthDeg, NextHeading, 0.05f))
	{
		HeadingFromNorthDeg = NextHeading;
		CurrentStripTranslationPx = NextTranslationPx;
		if (FallbackTicksStrip)
		{
			FallbackTicksStrip->SetRenderTranslation(FVector2D(CurrentStripTranslationPx, 0.0f));
		}
		if (RibbonTicksImage)
		{
			RibbonTicksImage->SetRenderTranslation(FVector2D(-SignedHeading * CompassPixelsPerDeg, 0.0f));
		}
		bSyncedOnce = true;
	}

	if (!InDistrictName.IsEmpty() && CachedDistrictName != InDistrictName)
	{
		CachedDistrictName = InDistrictName;
	}
	if (DistrictLabelText)
	{
		DistrictLabelText->SetText(FText::FromString(CachedDistrictName));
	}
}

void UMurimCompassWidget::SyncFromWorld()
{
	UWorld* World = GetWorld();
	if (!CachedGhostCamera.IsValid() && World)
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			CachedGhostCamera = GM->GetGhostCamera();
		}
	}

	float YawDeg = 0.0f;
	if (const AMurimGhostCamera* GhostCam = CachedGhostCamera.Get())
	{
		YawDeg = static_cast<float>(GhostCam->GetPose().YawDeg);
	}

	FString DistrictStr = CachedDistrictName;
	if (World)
	{
		if (const UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			DistrictStr = TW->GetCurrentDistrictDisplayName();
		}
	}

	UpdateFromCameraAndDistrict(YawDeg, DistrictStr);
}

FString UMurimCompassWidget::GetDistrictDisplayName() const
{
	return DistrictLabelText ? DistrictLabelText->GetText().ToString() : CachedDistrictName;
}
