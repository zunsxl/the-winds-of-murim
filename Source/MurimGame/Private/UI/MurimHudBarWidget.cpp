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

	HudBarBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudBarFrame"));
	HudBarBorder->SetPadding(FMargin(18.0f, 8.0f, 18.0f, 8.0f));
	HudBarBorder->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
	if (UCanvasPanelSlot* BarSlot = RootCanvas->AddChildToCanvas(HudBarBorder))
	{
		BarSlot->SetAnchors(FAnchors(0.015f, 0.015f, 0.015f, 0.015f));
		BarSlot->SetAlignment(FVector2D(0.0f, 0.0f));
		BarSlot->SetAutoSize(true);
	}

	UHorizontalBox* BarRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudBarRow"));
	HudBarBorder->SetContent(BarRow);

	SeasonIconImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudSeasonIcon"));
	AddBadgeItem(BarRow, SeasonIconImage, FMargin(0.0f, 0.0f, 6.0f, 0.0f));

	CalendarText = Helper->ConstructStyledText(WidgetTree, TEXT("HudCalendarText"),
	                                           TEXT("Year 1 \u00B7 Spring \u00B7 Day 1"), BodyPt);
	AddBadgeItem(BarRow, CalendarText, FMargin(0.0f, 0.0f, 10.0f, 0.0f));

	DialSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudDialSizer"));
	DialSizer->SetWidthOverride(44.0f);
	DialSizer->SetHeightOverride(44.0f);
	UOverlay* DialOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HudDialOverlay"));
	DialSizer->AddChild(DialOverlay);
	SunMoonDialBgImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialBg"));
	SunMoonDialNeedleImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialNeedle"));
	DialOverlay->AddChildToOverlay(SunMoonDialBgImage);
	DialOverlay->AddChildToOverlay(SunMoonDialNeedleImage);
	AddBadgeItem(BarRow, DialSizer, FMargin(0.0f, 0.0f, 6.0f, 0.0f));

	DayPhaseLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("HudDayPhaseLabel"), TEXT("Day"), BodyPt);
	AddBadgeItem(BarRow, DayPhaseLabelText, FMargin(0.0f, 0.0f, 10.0f, 0.0f));

	WeatherIconImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudWeatherIcon"));
	AddBadgeItem(BarRow, WeatherIconImage, FMargin(0.0f, 0.0f, 4.0f, 0.0f));
	WeatherLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("HudWeatherLabel"), TEXT("Clear"), BodyPt);
	AddBadgeItem(BarRow, WeatherLabelText, FMargin(0.0f, 0.0f, 2.0f, 0.0f));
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
		    Helper->MakeImageBrush(Theme.SunMoonDialBgPath, FVector2D(44.0, 44.0), FLinearColor::White));
	}
	if (SunMoonDialNeedleImage)
	{
		SunMoonDialNeedleImage->SetBrush(
		    Helper->MakeImageBrush(Theme.SunMoonDialNeedlePath, FVector2D(44.0, 44.0), FLinearColor::White));
		SunMoonDialNeedleImage->SetRenderTransformPivot(Theme.SunMoonDialPivot);
	}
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
		    Helper->MakeImageBrush(CurrentSeasonIconPath, FVector2D(28.0, 28.0), FLinearColor::White));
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
		    Helper->MakeImageBrush(CurrentWeatherIconPath, FVector2D(28.0, 28.0), FLinearColor::White));
	}
	if (WeatherLabelText)
	{
		WeatherLabelText->SetText(FText::FromString(WeatherDisplayName(Weather)));
	}
}

void UMurimHudBarWidget::ApplyDayPhaseDisplay(EMurimDayPhase Phase, float TimeOfDay01)
{
	CurrentDialAngleDeg = TimeOfDay01 * 360.0f;
	if (SunMoonDialNeedleImage)
	{
		SunMoonDialNeedleImage->SetRenderTransformAngle(CurrentDialAngleDeg);
	}
	if (DayPhaseLabelText)
	{
		DayPhaseLabelText->SetText(FText::FromString(DayPhaseDisplayName(Phase)));
	}
}

void UMurimHudBarWidget::RefreshFromTimeWeather()
{
	const UMurimTimeWeatherSubsystem* TW = CachedTimeWeather.Get();
	if (!TW)
	{
		return;
	}

	UMurimUIStyleHelper* Helper = GetStyleHelper();
	CachedYear = TW->GetYear();
	CachedSeason = TW->GetSeason();
	CachedDay = TW->GetDayOfSeason();

	if (CalendarText)
	{
		const FString Combined = FString::Printf(
		    TEXT("Year %d \u00B7 %s \u00B7 Day %d"),
		    CachedYear, *SeasonDisplayName(CachedSeason), CachedDay);
		CalendarText->SetText(FText::FromString(Combined));
	}

	ApplySeasonDisplay(CachedSeason, Helper);
	ApplyWeatherDisplay(TW->GetDisplayWeather(), Helper);
	ApplyDayPhaseDisplay(TW->GetDayPhase(), static_cast<float>(TW->GetClockModel().GetNormalizedTimeOfDay()));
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
