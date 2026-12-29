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
constexpr float CompassTileWidthPx = 360.0f * CompassPixelsPerDeg; // 1440 px per 360 deg cycle
constexpr int32 CompassTileCount = 4; // 5760 px total; center (2880 px) aligns directly to North (0 deg)

void PopulateCompassTicksTiles(UWidgetTree* WidgetTree, UHorizontalBox* TicksStrip,
                               TArray<TObjectPtr<UImage>>& OutTiles)
{
	OutTiles.Reset();
	for (int32 TileIdx = 0; TileIdx < CompassTileCount; ++TileIdx)
	{
		USizeBox* TileSizer = WidgetTree->ConstructWidget<USizeBox>(
		    USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CompassTicksSizer_%d"), TileIdx)));
		TileSizer->SetWidthOverride(CompassTileWidthPx);
		TileSizer->SetHeightOverride(28.0f);
		UImage* TileImg = WidgetTree->ConstructWidget<UImage>(
		    UImage::StaticClass(), FName(*FString::Printf(TEXT("CompassTicksTile_%d"), TileIdx)));
		TileSizer->AddChild(TileImg);
		if (UHorizontalBoxSlot* TileSlot = TicksStrip->AddChildToHorizontalBox(TileSizer))
		{
			TileSlot->SetVerticalAlignment(VAlign_Center);
		}
		OutTiles.Add(TileImg);
	}
}

void AddSpacerCell(UWidgetTree* WidgetTree, UHorizontalBox* Strip, FName CellName, float WidthPx)
{
	USizeBox* Spacer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), CellName);
	Spacer->SetWidthOverride(WidthPx);
	Spacer->SetHeightOverride(28.0f);
	if (UHorizontalBoxSlot* BoxSlot = Strip->AddChildToHorizontalBox(Spacer))
	{
		BoxSlot->SetVerticalAlignment(VAlign_Center);
	}
}

void PopulateCardinalLabelsStrip(UWidgetTree* WidgetTree, UMurimUIStyleHelper* Helper, const FMurimUIThemeConfig& Theme,
                                 UHorizontalBox* Strip)
{
	static const TCHAR* StepLabels[8] = {TEXT("N"), TEXT("NE"), TEXT("E"), TEXT("SE"),
	                                     TEXT("S"), TEXT("SW"), TEXT("W"), TEXT("NW")};
	const float StepWidthPx = 45.0f * CompassPixelsPerDeg; // 180 px
	// Align cell centers to multiples of 180 px (x = 180, 360, ..., 2880=N, ..., 5580) matching T_UI_CompassTicks gaps.
	AddSpacerCell(WidgetTree, Strip, TEXT("CompassLabelSpacerLeft"), StepWidthPx * 0.5f);
	const int32 TotalCells = CompassTileCount * 8 - 1; // 31 cells -> 90 + 31*180 + 90 = 5760 px
	for (int32 Idx = 1; Idx <= TotalCells; ++Idx)
	{
		const int32 Step = Idx % 8;
		USizeBox* CellSizer = WidgetTree->ConstructWidget<USizeBox>(
		    USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CompassCell_%d"), Idx)));
		CellSizer->SetWidthOverride(StepWidthPx);
		CellSizer->SetHeightOverride(28.0f);

		const bool bIsNorth = (Step == 0);
		const bool bIsCardinal = (Step % 2 == 0);
		const int32 FontPt =
		    bIsNorth ? Theme.BodyHudPt : (bIsCardinal ? FMath::Max(13, Theme.BodyHudPt - 1) : Theme.BodySmallPt);
		UTextBlock* TickTxt = Helper->ConstructStyledText(
		    WidgetTree, FName(*FString::Printf(TEXT("CompassTickTxt_%d"), Idx)), StepLabels[Step], FontPt, bIsNorth);
		const FLinearColor TickColor =
		    bIsNorth ? Theme.CinnabarBrightRim : (bIsCardinal ? Theme.BrightIvoryHighlight : Theme.BronzeGoldHighlight);
		TickTxt->SetColorAndOpacity(FSlateColor(TickColor));
		TickTxt->SetShadowOffset(FVector2D(1.0f, 1.0f));
		TickTxt->SetShadowColorAndOpacity(FLinearColor(0.0f, 0.0f, 0.0f, 0.90f));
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
	AddSpacerCell(WidgetTree, Strip, TEXT("CompassLabelSpacerRight"), StepWidthPx * 0.5f);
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

	// Use an auto-sized CanvasPanel child so Slate allocates the full 5760 px compass strip
	// instead of clamping CompassTrackOverlay to the 460 px clip viewport (which caused empty gaps at yaw 90-215 deg).
	CompassTrackCanvas =
	    WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("CompassTrackCanvas"));
	CompassTrackCanvas->SetClipping(EWidgetClipping::ClipToBounds);
	if (UOverlaySlot* CanvasSlot = TickClipOverlay->AddChildToOverlay(CompassTrackCanvas))
	{
		CanvasSlot->SetHorizontalAlignment(HAlign_Fill);
		CanvasSlot->SetVerticalAlignment(VAlign_Fill);
	}

	CompassTrackOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("CompassTrackOverlay"));
	if (UCanvasPanelSlot* TrackSlot = CompassTrackCanvas->AddChildToCanvas(CompassTrackOverlay))
	{
		TrackSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		TrackSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		TrackSlot->SetAutoSize(true);
	}

	RibbonTicksStrip =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("CompassTicksStrip"));
	PopulateCompassTicksTiles(WidgetTree, RibbonTicksStrip, RibbonTickTiles);
	if (UOverlaySlot* TexSlot = CompassTrackOverlay->AddChildToOverlay(RibbonTicksStrip))
	{
		TexSlot->SetHorizontalAlignment(HAlign_Center);
		TexSlot->SetVerticalAlignment(VAlign_Center);
	}

	CardinalLabelsStrip =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("CompassCardinalLabelsStrip"));
	PopulateCardinalLabelsStrip(WidgetTree, Helper, Theme, CardinalLabelsStrip);
	if (UOverlaySlot* StripSlot = CompassTrackOverlay->AddChildToOverlay(CardinalLabelsStrip))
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

	DistrictSubtitleBorder =
	    WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CompassDistrictSubtitleFrame"));
	DistrictSubtitleBorder->SetPadding(FMargin(14.0f, 3.0f));
	DistrictSubtitleBorder->SetVisibility(ESlateVisibility::SelfHitTestInvisible);

	DistrictLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("CompassDistrictLabel"), CachedDistrictName,
	                                                Theme.BodySmallPt, false);
	DistrictLabelText->SetJustification(ETextJustify::Center);
	DistrictLabelText->SetColorAndOpacity(FSlateColor(Theme.BronzeGoldHighlight));
	DistrictSubtitleBorder->SetContent(DistrictLabelText);

	if (UVerticalBoxSlot* DistSlot = RootStack->AddChildToVerticalBox(DistrictSubtitleBorder))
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
		RibbonBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.CompassRibbonFramePath, FMargin(0.08f, 0.24f),
		                                                  Theme.PanelSlate, Theme.BronzeGold, 1.5f));
	}
	const bool bHasTicksTex = Helper->ResolveTexture(Theme.CompassTicksPath) != nullptr;
	for (UImage* TileImg : RibbonTickTiles)
	{
		if (TileImg)
		{
			TileImg->SetBrush(Helper->MakeImageBrush(Theme.CompassTicksPath, FVector2D(CompassTileWidthPx, 28.0),
			                                         FLinearColor::White));
		}
	}
	if (RibbonTicksStrip)
	{
		RibbonTicksStrip->SetVisibility(bHasTicksTex ? ESlateVisibility::SelfHitTestInvisible
		                                             : ESlateVisibility::Collapsed);
	}
	if (CardinalLabelsStrip)
	{
		CardinalLabelsStrip->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	}
	if (CenterMarkImage)
	{
		CenterMarkImage->SetBrush(
		    Helper->MakeImageBrush(Theme.CompassCenterMarkPath, FVector2D(14.0, 14.0), Theme.CinnabarBrightRim));
	}
	if (DistrictSubtitleBorder)
	{
		const FLinearColor LacquerBackdrop(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 0.94f);
		DistrictSubtitleBorder->SetBrush(Helper->MakeNineSliceBrush(
		    Theme.InteractPromptFramePath, Theme.InteractPromptMargin, LacquerBackdrop, Theme.BronzeGoldShadow, 1.0f));
	}
	if (DistrictLabelText)
	{
		DistrictLabelText->SetColorAndOpacity(FSlateColor(Theme.BronzeGoldHighlight));
	}
	bSyncedOnce = false;
	bDistrictLabelSynced = false;
	LastPolledDistrictId = EMurimDistrictId::Count;
	SyncFromWorld();
}

AMurimGameMode* UMurimCompassWidget::ResolveGameModeCached()
{
	if (CachedGameMode.IsValid())
	{
		return CachedGameMode.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		CachedGameMode = World->GetAuthGameMode<AMurimGameMode>();
	}
	return CachedGameMode.Get();
}

UMurimTimeWeatherSubsystem* UMurimCompassWidget::ResolveTimeWeatherCached()
{
	if (CachedTimeWeather.IsValid())
	{
		return CachedTimeWeather.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		CachedTimeWeather = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
	}
	return CachedTimeWeather.Get();
}

void UMurimCompassWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (!CachedGhostCamera.IsValid())
	{
		if (const AMurimGameMode* GM = ResolveGameModeCached())
		{
			CachedGhostCamera = GM->GetGhostCamera();
		}
	}
	ResolveTimeWeatherCached();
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
	const float NextHeading = static_cast<float>(MurimCoreMath::WrapAngle360(static_cast<double>(CameraYawDeg) + 90.0));
	// Map [0, 360) around center repeat band (center cell = S in middle repeat, N centered via signed [-180, 180])
	float SignedHeading = NextHeading;
	if (SignedHeading > 180.0f)
	{
		SignedHeading -= 360.0f;
	}
	// Track center (2880 px across 4 x 1440 px tiles) aligns directly to North (0 deg),
	// so SignedHeading in [-180, +180] translates symmetrically by [-720, +720] px, keeping
	// the 460 px viewport 100% covered across [1930, 3830] inside [0, 5760] at every yaw.
	const float NextTranslationPx = -SignedHeading * CompassPixelsPerDeg;

	if (!bSyncedOnce || !FMath::IsNearlyEqual(HeadingFromNorthDeg, NextHeading, 0.05f))
	{
		HeadingFromNorthDeg = NextHeading;
		CurrentStripTranslationPx = NextTranslationPx;
		if (CompassTrackOverlay)
		{
			CompassTrackOverlay->SetRenderTranslation(FVector2D(CurrentStripTranslationPx, 0.0f));
		}
		bSyncedOnce = true;
	}

	const bool bDistrictChanged = !InDistrictName.IsEmpty() && CachedDistrictName != InDistrictName;
	if (bDistrictChanged)
	{
		CachedDistrictName = InDistrictName;
	}
	if (DistrictLabelText && (!bDistrictLabelSynced || bDistrictChanged))
	{
		DistrictLabelText->SetText(FText::FromString(CachedDistrictName));
		bDistrictLabelSynced = true;
	}
}

void UMurimCompassWidget::SyncFromWorld()
{
	const AMurimGameMode* GM = ResolveGameModeCached();
	// Leave the widget ticking so switching back to inspection restores the ribbon immediately.
	if (UWidget* Root = GetRootWidget())
	{
		Root->SetVisibility(GM && GM->IsHeroActive() ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);
	}
	if (!CachedGhostCamera.IsValid() && GM)
	{
		CachedGhostCamera = GM->GetGhostCamera();
	}

	float YawDeg = 0.0f;
	FMurimViewPose View;
	if (GM && GM->IsHeroActive() && GM->GetViewPose(View))
	{
		YawDeg = static_cast<float>(View.YawDeg);
	}
	else if (const AMurimGhostCamera* GhostCam = CachedGhostCamera.Get())
	{
		YawDeg = static_cast<float>(GhostCam->GetPose().YawDeg);
	}

	if (const UMurimTimeWeatherSubsystem* TW = ResolveTimeWeatherCached())
	{
		const EMurimDistrictId LiveDistrictId = TW->GetCurrentDistrict();
		if (!bDistrictLabelSynced || LiveDistrictId != LastPolledDistrictId)
		{
			LastPolledDistrictId = LiveDistrictId;
			UpdateFromCameraAndDistrict(YawDeg, TW->GetCurrentDistrictDisplayName());
			return;
		}
	}

	UpdateFromCameraAndDistrict(YawDeg, CachedDistrictName);
}

FString UMurimCompassWidget::GetDistrictDisplayName() const
{
	return DistrictLabelText ? DistrictLabelText->GetText().ToString() : CachedDistrictName;
}
