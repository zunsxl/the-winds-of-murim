#include "UI/MurimHudBarWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"

namespace
{
void AddBadgeItem(UHorizontalBox* Row, UWidget* Child, const FMargin& Pad)
{
	if (Row && Child)
	{
		if (UHorizontalBoxSlot* Slot = Row->AddChildToHorizontalBox(Child))
		{
			Slot->SetPadding(Pad);
			Slot->SetVerticalAlignment(VAlign_Center);
		}
	}
}

FString SeasonDisplayName(EMurimSeason Season)
{
	switch (Season)
	{
	case EMurimSeason::Summer:
		return TEXT("Summer");
	case EMurimSeason::Autumn:
		return TEXT("Autumn");
	case EMurimSeason::Winter:
		return TEXT("Winter");
	case EMurimSeason::Spring:
	default:
		return TEXT("Spring");
	}
}

FString DayPhaseDisplayName(EMurimDayPhase Phase)
{
	switch (Phase)
	{
	case EMurimDayPhase::Dawn:
		return TEXT("Dawn");
	case EMurimDayPhase::Dusk:
		return TEXT("Dusk");
	case EMurimDayPhase::Night:
		return TEXT("Night");
	case EMurimDayPhase::Day:
	default:
		return TEXT("Day");
	}
}

FString WeatherDisplayName(EMurimWeatherState Weather)
{
	switch (Weather)
	{
	case EMurimWeatherState::OvercastMist:
		return TEXT("Overcast / Valley Mist");
	case EMurimWeatherState::Rain:
		return TEXT("Rain");
	case EMurimWeatherState::Snow:
		return TEXT("Snow");
	case EMurimWeatherState::Clear:
	default:
		return TEXT("Clear");
	}
}
struct FHudLabelsWidgets
{
	TObjectPtr<UImage> SeasonIcon;
	TObjectPtr<UTextBlock> CalendarText;
	TObjectPtr<UImage> WeatherIcon;
	TObjectPtr<UTextBlock> DayPhaseLabel;
	TObjectPtr<UTextBlock> WeatherLabel;
};

UVerticalBox* BuildHudLabelsColumn(
    UWidgetTree* Tree, UMurimUIStyleHelper* Helper, int32 BodyPt, FHudLabelsWidgets& OutWidgets)
{
	UVerticalBox* LabelsCol =
	    Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HudLabelsCol"));

	UHorizontalBox* CalendarRow =
	    Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudCalendarRow"));
	OutWidgets.SeasonIcon = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudSeasonIcon"));
	AddBadgeItem(CalendarRow, OutWidgets.SeasonIcon, FMargin(0.0f, 0.0f, 8.0f, 0.0f));
	OutWidgets.CalendarText = Helper->ConstructStyledText(
	    Tree, TEXT("HudCalendarText"), TEXT("Year 1 \u00B7 Spring \u00B7 Day 1"), BodyPt);
	AddBadgeItem(CalendarRow, OutWidgets.CalendarText, FMargin(0.0f));
	if (UVerticalBoxSlot* CalRowSlot = LabelsCol->AddChildToVerticalBox(CalendarRow))
	{
		CalRowSlot->SetHorizontalAlignment(HAlign_Left);
		CalRowSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));
	}

	UHorizontalBox* StatusRow =
	    Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudStatusRow"));
	OutWidgets.WeatherIcon = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudWeatherIcon"));
	AddBadgeItem(StatusRow, OutWidgets.WeatherIcon, FMargin(0.0f, 0.0f, 8.0f, 0.0f));
	OutWidgets.DayPhaseLabel = Helper->ConstructStyledText(Tree, TEXT("HudDayPhaseLabel"), TEXT("Day"), BodyPt);
	AddBadgeItem(StatusRow, OutWidgets.DayPhaseLabel, FMargin(0.0f));
	UTextBlock* PhaseWeatherSep =
	    Helper->ConstructStyledText(Tree, TEXT("HudPhaseWeatherSep"), TEXT(" \u00B7 "), BodyPt);
	AddBadgeItem(StatusRow, PhaseWeatherSep, FMargin(0.0f));
	OutWidgets.WeatherLabel = Helper->ConstructStyledText(Tree, TEXT("HudWeatherLabel"), TEXT("Clear"), BodyPt);
	AddBadgeItem(StatusRow, OutWidgets.WeatherLabel, FMargin(0.0f));
	if (UVerticalBoxSlot* StatusRowSlot = LabelsCol->AddChildToVerticalBox(StatusRow))
	{
		StatusRowSlot->SetHorizontalAlignment(HAlign_Left);
	}
	return LabelsCol;
}
} // namespace

UMurimHudBarWidget::UMurimHudBarWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
}

void UMurimHudBarWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const int32 BodyPt = Helper->GetTheme().BodyHudPt;

	UCanvasPanel* RootCanvas =
	    WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("HudBarRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	// ART-012 (Owner Pick 8C Bronze Seal): Lower-left compact dark lacquer badge
	HudBarBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudBarFrame"));
	HudBarBorder->SetPadding(FMargin(18.0f, 12.0f, 22.0f, 12.0f));
	HudBarBorder->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	if (UCanvasPanelSlot* BarSlot = RootCanvas->AddChildToCanvas(HudBarBorder))
	{
		BarSlot->SetAnchors(FAnchors(0.015f, 0.985f, 0.015f, 0.985f));
		BarSlot->SetAlignment(FVector2D(0.0f, 1.0f));
		BarSlot->SetAutoSize(true);
	}

	UHorizontalBox* BarRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudBarRow"));
	HudBarBorder->SetContent(BarRow);

	// Left: Sun/Moon phase dial spanning the two label rows
	DialSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudDialSizer"));
	DialSizer->SetWidthOverride(64.0f);
	DialSizer->SetHeightOverride(64.0f);
	UOverlay* DialOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HudDialOverlay"));
	DialSizer->AddChild(DialOverlay);
	SunMoonDialBgImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialBg"));
	SunMoonDialNeedleImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialNeedle"));
	DialOverlay->AddChildToOverlay(SunMoonDialBgImage);
	DialOverlay->AddChildToOverlay(SunMoonDialNeedleImage);
	AddBadgeItem(BarRow, DialSizer, FMargin(0.0f, 0.0f, 14.0f, 0.0f));

	// Right: Two rows of ivory labels and icons (Row 1: Season + Calendar; Row 2: Weather + Phase · Weather)
	FHudLabelsWidgets LabelRefs;
	UVerticalBox* LabelsCol = BuildHudLabelsColumn(WidgetTree, Helper, BodyPt, LabelRefs);
	SeasonIconImage = LabelRefs.SeasonIcon;
	CalendarText = LabelRefs.CalendarText;
	WeatherIconImage = LabelRefs.WeatherIcon;
	DayPhaseLabelText = LabelRefs.DayPhaseLabel;
	WeatherLabelText = LabelRefs.WeatherLabel;
	AddBadgeItem(BarRow, LabelsCol, FMargin(0.0f));
}

void UMurimHudBarWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (HudBarBorder)
	{
		HudBarBorder->SetBrush(
		    Helper->MakeNineSliceBrush(Theme.HudBarFramePath, Theme.HudBarMargin, Theme.PanelSlate, Theme.BronzeGold, 1.5f));
	}
	if (SunMoonDialBgImage)
	{
		SunMoonDialBgImage->SetBrush(
		    Helper->MakeImageBrush(Theme.SunMoonDialBgPath, FVector2D(64.0, 64.0), FLinearColor::White));
	}
	if (SunMoonDialNeedleImage)
	{
		SunMoonDialNeedleImage->SetBrush(
		    Helper->MakeImageBrush(Theme.SunMoonDialNeedlePath, FVector2D(64.0, 64.0), FLinearColor::White));
		SunMoonDialNeedleImage->SetRenderTransformPivot(Theme.SunMoonDialPivot);
	}
	bHudDisplaySynced = false;
	RefreshFromTimeWeather();
}

void UMurimHudBarWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (!CachedTimeWeather.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			BindToTimeWeather(World->GetSubsystem<UMurimTimeWeatherSubsystem>());
		}
	}
}

void UMurimHudBarWidget::NativeDestruct()
{
	UnbindTimeWeather();
	Super::NativeDestruct();
}

void UMurimHudBarWidget::BindToTimeWeather(UMurimTimeWeatherSubsystem* InTimeWeather)
{
	UnbindTimeWeather();
	CachedTimeWeather = InTimeWeather;
	if (InTimeWeather)
	{
		TimeWeatherHandle =
		    InTimeWeather->OnTimeWeatherChanged().AddUObject(this, &UMurimHudBarWidget::RefreshFromTimeWeather);
		RefreshFromTimeWeather();
	}
}

void UMurimHudBarWidget::UnbindTimeWeather()
{
	if (UMurimTimeWeatherSubsystem* TW = CachedTimeWeather.Get())
	{
		TW->OnTimeWeatherChanged().Remove(TimeWeatherHandle);
	}
	TimeWeatherHandle.Reset();
}

void UMurimHudBarWidget::ApplySeasonDisplay(EMurimSeason Season, UMurimUIStyleHelper* Helper)
{
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	switch (Season)
	{
	case EMurimSeason::Summer:
		CurrentSeasonIconPath = Theme.SeasonSummerIconPath;
		break;
	case EMurimSeason::Autumn:
		CurrentSeasonIconPath = Theme.SeasonAutumnIconPath;
		break;
	case EMurimSeason::Winter:
		CurrentSeasonIconPath = Theme.SeasonWinterIconPath;
		break;
	case EMurimSeason::Spring:
	default:
		CurrentSeasonIconPath = Theme.SeasonSpringIconPath;
		break;
	}
	if (SeasonIconImage)
	{
		SeasonIconImage->SetBrush(
		    Helper->MakeImageBrush(CurrentSeasonIconPath, FVector2D(22.0, 22.0), FLinearColor::White));
	}
}

void UMurimHudBarWidget::ApplyWeatherDisplay(EMurimWeatherState Weather, UMurimUIStyleHelper* Helper)
{
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	switch (Weather)
	{
	case EMurimWeatherState::OvercastMist:
		CurrentWeatherIconPath = Theme.WeatherMistIconPath;
		break;
	case EMurimWeatherState::Rain:
		CurrentWeatherIconPath = Theme.WeatherRainIconPath;
		break;
	case EMurimWeatherState::Snow:
		CurrentWeatherIconPath = Theme.WeatherSnowIconPath;
		break;
	case EMurimWeatherState::Clear:
	default:
		CurrentWeatherIconPath = Theme.WeatherClearIconPath;
		break;
	}
	if (WeatherIconImage)
	{
		WeatherIconImage->SetBrush(
		    Helper->MakeImageBrush(CurrentWeatherIconPath, FVector2D(22.0, 22.0), FLinearColor::White));
	}
	if (WeatherLabelText)
	{
		WeatherLabelText->SetText(FText::FromString(WeatherDisplayName(Weather)));
	}
}

void UMurimHudBarWidget::ApplyDayPhaseDisplay(EMurimDayPhase Phase, float TimeOfDay01)
{
	const float NextDialAngleDeg = TimeOfDay01 * 360.0f;
	if (!bHudDisplaySynced || !FMath::IsNearlyEqual(CurrentDialAngleDeg, NextDialAngleDeg, 0.05f))
	{
		CurrentDialAngleDeg = NextDialAngleDeg;
		if (SunMoonDialNeedleImage)
		{
			SunMoonDialNeedleImage->SetRenderTransformAngle(CurrentDialAngleDeg);
		}
	}
	if (DayPhaseLabelText && (!bHudDisplaySynced || Phase != CachedDayPhase))
	{
		DayPhaseLabelText->SetText(FText::FromString(DayPhaseDisplayName(Phase)));
	}
	CachedDayPhase = Phase;
}

void UMurimHudBarWidget::RefreshFromTimeWeather()
{
	const UMurimTimeWeatherSubsystem* TW = CachedTimeWeather.Get();
	if (!TW)
	{
		return;
	}

	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const int32 NextYear = TW->GetYear();
	const EMurimSeason NextSeason = TW->GetSeason();
	const int32 NextDay = TW->GetDayOfSeason();
	const EMurimWeatherState NextWeather = TW->GetDisplayWeather();
	const EMurimDayPhase NextPhase = TW->GetDayPhase();

	const bool bCalendarChanged =
	    !bHudDisplaySynced || NextYear != CachedYear || NextSeason != CachedSeason || NextDay != CachedDay;
	const bool bSeasonChanged = !bHudDisplaySynced || NextSeason != CachedSeason;
	const bool bWeatherChanged = !bHudDisplaySynced || NextWeather != CachedWeather;

	CachedYear = NextYear;
	CachedSeason = NextSeason;
	CachedDay = NextDay;
	CachedWeather = NextWeather;

	if (CalendarText && bCalendarChanged)
	{
		const FString Combined = FString::Printf(
		    TEXT("Year %d \u00B7 %s \u00B7 Day %d"),
		    CachedYear, *SeasonDisplayName(CachedSeason), CachedDay);
		CalendarText->SetText(FText::FromString(Combined));
	}

	if (bSeasonChanged)
	{
		ApplySeasonDisplay(CachedSeason, Helper);
	}
	if (bWeatherChanged)
	{
		ApplyWeatherDisplay(CachedWeather, Helper);
	}
	ApplyDayPhaseDisplay(NextPhase, static_cast<float>(TW->GetClockModel().GetNormalizedTimeOfDay()));
	bHudDisplaySynced = true;
}

FString UMurimHudBarWidget::GetCalendarText() const
{
	return CalendarText ? CalendarText->GetText().ToString() : FString();
}

FString UMurimHudBarWidget::GetYearText() const
{
	return FString::Printf(TEXT("Year %d"), CachedYear);
}

FString UMurimHudBarWidget::GetSeasonText() const
{
	return SeasonDisplayName(CachedSeason);
}

FString UMurimHudBarWidget::GetDayText() const
{
	return FString::Printf(TEXT("Day %d"), CachedDay);
}

FString UMurimHudBarWidget::GetDayPhaseText() const
{
	return DayPhaseLabelText ? DayPhaseLabelText->GetText().ToString() : TEXT("Day");
}

FString UMurimHudBarWidget::GetWeatherText() const
{
	return WeatherLabelText ? WeatherLabelText->GetText().ToString() : TEXT("Clear");
}

FMargin UMurimHudBarWidget::GetHudBarPadding() const
{
	return HudBarBorder ? HudBarBorder->GetPadding() : FMargin();
}

FVector2D UMurimHudBarWidget::GetDialSizePx() const
{
	if (DialSizer)
	{
		return FVector2D(DialSizer->GetWidthOverride(), DialSizer->GetHeightOverride());
	}
	return FVector2D::ZeroVector;
}

bool UMurimHudBarWidget::HasDuplicateSeasonLabelWidget() const
{
	if (!WidgetTree)
	{
		return false;
	}
	TArray<UWidget*> Widgets;
	WidgetTree->GetAllWidgets(Widgets);
	int32 CalendarHits = 0;
	for (const UWidget* W : Widgets)
	{
		if (const UTextBlock* Txt = Cast<UTextBlock>(W))
		{
			const FString S = Txt->GetText().ToString();
			if (S == TEXT("Spring") || S == TEXT("Summer") || S == TEXT("Autumn") || S == TEXT("Winter"))
			{
				++CalendarHits;
			}
		}
	}
	return CalendarHits > 0;
}

bool UMurimHudBarWidget::HasAnyInteractiveButtons() const
{
	if (!WidgetTree)
	{
		return false;
	}
	TArray<UWidget*> Widgets;
	WidgetTree->GetAllWidgets(Widgets);
	for (const UWidget* W : Widgets)
	{
		if (W && W->IsA<UButton>())
		{
			return true;
		}
	}
	return false;
}
