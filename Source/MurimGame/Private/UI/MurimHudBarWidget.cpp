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
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"

namespace
{
void AddRowItem(UHorizontalBox* Row, UWidget* Child, const FMargin& Pad)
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
} // namespace

UMurimHudBarWidget::UMurimHudBarWidget(const FObjectInitializer& ObjectInitializer) : Super(ObjectInitializer)
{
	bConsumesPointerForHud = true;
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
	HudBarBorder->SetPadding(FMargin(26.0f, 8.0f, 26.0f, 8.0f));
	HudBarBorder->SetVisibility(ESlateVisibility::Visible);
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
	AddRowItem(BarRow, SeasonIconImage, FMargin(2.0f, 0.0f, 6.0f, 0.0f));

	CalendarText = Helper->ConstructStyledText(WidgetTree, TEXT("HudCalendarText"),
	                                           TEXT("Year 1 \u00B7 Spring \u00B7 Day 1"), BodyPt);
	AddRowItem(BarRow, CalendarText, FMargin(0.0f, 0.0f, 10.0f, 0.0f));

	DialSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudDialSizer"));
	DialSizer->SetWidthOverride(50.0f);
	DialSizer->SetHeightOverride(50.0f);
	UOverlay* DialOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HudDialOverlay"));
	DialSizer->AddChild(DialOverlay);
	SunMoonDialBgImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialBg"));
	SunMoonDialNeedleImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudDialNeedle"));
	DialOverlay->AddChildToOverlay(SunMoonDialBgImage);
	DialOverlay->AddChildToOverlay(SunMoonDialNeedleImage);
	AddRowItem(BarRow, DialSizer, FMargin(0.0f, 0.0f, 6.0f, 0.0f));

	DayPhaseLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("HudDayPhaseLabel"), TEXT("Day"), BodyPt);
	AddRowItem(BarRow, DayPhaseLabelText, FMargin(0.0f, 0.0f, 8.0f, 0.0f));

	WeatherIconImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("HudWeatherIcon"));
	AddRowItem(BarRow, WeatherIconImage, FMargin(0.0f, 0.0f, 4.0f, 0.0f));
	WeatherLabelText = Helper->ConstructStyledText(WidgetTree, TEXT("HudWeatherLabel"), TEXT("Clear"), BodyPt);
	AddRowItem(BarRow, WeatherLabelText, FMargin(0.0f, 0.0f, 8.0f, 0.0f));

	BuildClockButtonsSection(BarRow, Helper, Helper->GetTheme().BodySmallPt);
}

void UMurimHudBarWidget::BuildClockButtonsSection(UHorizontalBox* BarRow, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	PauseBtn = Helper->ConstructInkButton(WidgetTree, TEXT("HudPauseBtn"), TEXT("Pause"), BodyPt, true);
	NormalBtn = Helper->ConstructInkButton(WidgetTree, TEXT("HudNormalBtn"), TEXT("1\u00D7"), BodyPt, true);
	FastBtn = Helper->ConstructInkButton(WidgetTree, TEXT("HudFastBtn"), TEXT("4\u00D7"), BodyPt, true);
	FastestBtn = Helper->ConstructInkButton(WidgetTree, TEXT("HudFastestBtn"), TEXT("12\u00D7"), BodyPt, true);
	MenuBtn = Helper->ConstructInkButton(WidgetTree, TEXT("HudMenuBtn"), TEXT("Menu"), BodyPt, true);

	AddRowItem(BarRow, PauseBtn.OuterFrame, FMargin(2.0f, 0.0f));
	AddRowItem(BarRow, NormalBtn.OuterFrame, FMargin(2.0f, 0.0f));
	AddRowItem(BarRow, FastBtn.OuterFrame, FMargin(2.0f, 0.0f));
	AddRowItem(BarRow, FastestBtn.OuterFrame, FMargin(2.0f, 0.0f));
	AddRowItem(BarRow, MenuBtn.OuterFrame, FMargin(6.0f, 0.0f, 2.0f, 0.0f));
}

void UMurimHudBarWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (HudBarBorder)
	{
		HudBarBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.HudBarFramePath, Theme.HudBarMargin, Theme.PanelSlate,
		                                                  Theme.BronzeGold, 1.5f));
	}
	if (SunMoonDialBgImage)
	{
		SunMoonDialBgImage->SetBrush(
		    Helper->MakeImageBrush(Theme.SunMoonDialBgPath, FVector2D(50.0, 50.0), FLinearColor::White));
	}
	if (SunMoonDialNeedleImage)
	{
		SunMoonDialNeedleImage->SetBrush(
		    Helper->MakeImageBrush(Theme.SunMoonDialNeedlePath, FVector2D(50.0, 50.0), FLinearColor::White));
		SunMoonDialNeedleImage->SetRenderTransformPivot(Theme.SunMoonDialPivot);
	}

	const FVector2D IconSize(18.0, 18.0);
	if (PauseBtn.IconImage)
	{
		PauseBtn.IconImage->SetBrush(Helper->MakeImageBrush(Theme.ClockPauseIconPath, IconSize, Theme.WarmIvoryText));
	}
	if (NormalBtn.IconImage)
	{
		NormalBtn.IconImage->SetBrush(Helper->MakeImageBrush(Theme.ClockNormalIconPath, IconSize, Theme.WarmIvoryText));
	}
	if (FastBtn.IconImage)
	{
		FastBtn.IconImage->SetBrush(Helper->MakeImageBrush(Theme.ClockFastIconPath, IconSize, Theme.WarmIvoryText));
	}
	if (FastestBtn.IconImage)
	{
		FastestBtn.IconImage->SetBrush(
		    Helper->MakeImageBrush(Theme.ClockFastestIconPath, IconSize, Theme.WarmIvoryText));
	}
	if (MenuBtn.IconImage)
	{
		MenuBtn.IconImage->SetBrush(Helper->MakeImageBrush(Theme.MenuIconPath, IconSize, Theme.WarmIvoryText));
	}

	Helper->ApplyInkButtonVisualState(MenuBtn, EMurimControlState::Idle, false);
	bDisplayCacheValid = false;
	RefreshFromTimeWeather();
}

void UMurimHudBarWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (PauseBtn.Button)
	{
		PauseBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimHudBarWidget::ClickPauseButton);
	}
	if (NormalBtn.Button)
	{
		NormalBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimHudBarWidget::ClickNormalButton);
	}
	if (FastBtn.Button)
	{
		FastBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimHudBarWidget::ClickFastButton);
	}
	if (FastestBtn.Button)
	{
		FastestBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimHudBarWidget::ClickFastestButton);
	}
	if (MenuBtn.Button)
	{
		MenuBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimHudBarWidget::ClickMenuButton);
	}

	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			if (CachedTimeWeather.Get() != TW || !TimeWeatherChangedHandle.IsValid())
			{
				UnbindTimeWeather();
				CachedTimeWeather = TW;
				TimeWeatherChangedHandle =
				    TW->OnTimeWeatherChanged().AddUObject(this, &UMurimHudBarWidget::RefreshFromTimeWeather);
			}
		}
	}
	RefreshFromTimeWeather();
}

void UMurimHudBarWidget::NativeDestruct()
{
	if (PauseBtn.Button)
	{
		PauseBtn.Button->OnClicked.RemoveAll(this);
	}
	if (NormalBtn.Button)
	{
		NormalBtn.Button->OnClicked.RemoveAll(this);
	}
	if (FastBtn.Button)
	{
		FastBtn.Button->OnClicked.RemoveAll(this);
	}
	if (FastestBtn.Button)
	{
		FastestBtn.Button->OnClicked.RemoveAll(this);
	}
	if (MenuBtn.Button)
	{
		MenuBtn.Button->OnClicked.RemoveAll(this);
	}
	if (UMurimTimeWeatherSubsystem* TW = CachedTimeWeather.Get())
	{
		TW->OnTimeWeatherChanged().Remove(TimeWeatherChangedHandle);
	}
	TimeWeatherChangedHandle.Reset();
	CachedTimeWeather.Reset();
	Super::NativeDestruct();
}

void UMurimHudBarWidget::UnbindTimeWeather()
{
	if (UMurimTimeWeatherSubsystem* OldTW = CachedTimeWeather.Get())
	{
		if (TimeWeatherChangedHandle.IsValid())
		{
			OldTW->OnTimeWeatherChanged().Remove(TimeWeatherChangedHandle);
		}
	}
	TimeWeatherChangedHandle.Reset();
	CachedTimeWeather.Reset();
}

void UMurimHudBarWidget::BindToTimeWeather(UMurimTimeWeatherSubsystem* InTimeWeather)
{
	if (CachedTimeWeather.Get() == InTimeWeather && (!InTimeWeather || TimeWeatherChangedHandle.IsValid()))
	{
		if (InTimeWeather)
		{
			RefreshFromTimeWeather();
		}
		return;
	}
	UnbindTimeWeather();
	CachedTimeWeather = InTimeWeather;
	if (InTimeWeather)
	{
		TimeWeatherChangedHandle =
		    InTimeWeather->OnTimeWeatherChanged().AddUObject(this, &UMurimHudBarWidget::RefreshFromTimeWeather);
		RefreshFromTimeWeather();
	}
}

void UMurimHudBarWidget::RefreshFromTimeWeather()
{
	UWorld* World = GetWorld();
	UMurimTimeWeatherSubsystem* TW = CachedTimeWeather.Get();
	if (!TW && World)
	{
		TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>();
		CachedTimeWeather = TW;
	}
	if (!TW)
	{
		return;
	}

	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const int32 Year = TW->GetYear();
	const int32 Day = TW->GetDayOfSeason();
	const EMurimSeason Season = TW->GetSeason();
	const bool bCalendarDirty = !bDisplayCacheValid || Year != CachedYear || Day != CachedDay || Season != CachedSeason;

	ApplySeasonDisplay(Season, Helper);
	ApplyWeatherDisplay(TW->GetDisplayWeather(), Helper);
	ApplyDayPhaseDisplay(TW->GetDayPhase(), TW->GetMpcParameterSnapshot().TimeOfDay01);
	UpdateClockButtonStates(TW->IsPaused(), TW->GetActiveSpeed());

	if (bCalendarDirty)
	{
		CachedYear = Year;
		CachedDay = Day;
		if (CalendarText)
		{
			const FString CalStr =
			    FString::Printf(TEXT("Year %d \u00B7 %s \u00B7 Day %d"), CachedYear, *GetSeasonText(), CachedDay);
			CalendarText->SetText(FText::FromString(CalStr));
		}
	}
	bDisplayCacheValid = true;
}

void UMurimHudBarWidget::ApplySeasonDisplay(EMurimSeason Season, UMurimUIStyleHelper* Helper)
{
	if (bDisplayCacheValid && Season == CachedSeason)
	{
		return;
	}
	CachedSeason = Season;
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	FString Label = TEXT("Spring");
	CurrentSeasonIconPath = Theme.SeasonSpringIconPath;
	switch (Season)
	{
	case EMurimSeason::Summer:
		Label = TEXT("Summer");
		CurrentSeasonIconPath = Theme.SeasonSummerIconPath;
		break;
	case EMurimSeason::Autumn:
		Label = TEXT("Autumn");
		CurrentSeasonIconPath = Theme.SeasonAutumnIconPath;
		break;
	case EMurimSeason::Winter:
		Label = TEXT("Winter");
		CurrentSeasonIconPath = Theme.SeasonWinterIconPath;
		break;
	case EMurimSeason::Spring:
	default:
		break;
	}
	CurrentSeasonLabel = Label;
	if (SeasonIconImage)
	{
		SeasonIconImage->SetBrush(
		    Helper->MakeImageBrush(CurrentSeasonIconPath, FVector2D(22.0, 22.0), Theme.WarmIvoryText));
	}
}

void UMurimHudBarWidget::ApplyWeatherDisplay(EMurimWeatherState Weather, UMurimUIStyleHelper* Helper)
{
	if (bDisplayCacheValid && Weather == CachedWeather)
	{
		return;
	}
	CachedWeather = Weather;
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	FString Label = TEXT("Clear");
	CurrentWeatherIconPath = Theme.WeatherClearIconPath;
	switch (Weather)
	{
	case EMurimWeatherState::OvercastMist:
		Label = TEXT("Overcast / Valley Mist");
		CurrentWeatherIconPath = Theme.WeatherMistIconPath;
		break;
	case EMurimWeatherState::Rain:
		Label = TEXT("Rain");
		CurrentWeatherIconPath = Theme.WeatherRainIconPath;
		break;
	case EMurimWeatherState::Snow:
		Label = TEXT("Snow");
		CurrentWeatherIconPath = Theme.WeatherSnowIconPath;
		break;
	case EMurimWeatherState::Clear:
	default:
		break;
	}
	if (WeatherLabelText)
	{
		WeatherLabelText->SetText(FText::FromString(Label));
	}
	if (WeatherIconImage)
	{
		WeatherIconImage->SetBrush(
		    Helper->MakeImageBrush(CurrentWeatherIconPath, FVector2D(22.0, 22.0), Theme.WarmIvoryText));
	}
}

void UMurimHudBarWidget::ApplyDayPhaseDisplay(EMurimDayPhase Phase, float TimeOfDay01)
{
	const float NewDialAngleDeg = TimeOfDay01 * 360.0f;
	if (!bDisplayCacheValid || !FMath::IsNearlyEqual(NewDialAngleDeg, CurrentDialAngleDeg, 0.05f))
	{
		CurrentDialAngleDeg = NewDialAngleDeg;
		if (SunMoonDialNeedleImage)
		{
			SunMoonDialNeedleImage->SetRenderTransformPivot(GetStyleHelper()->GetTheme().SunMoonDialPivot);
			SunMoonDialNeedleImage->SetRenderTransformAngle(CurrentDialAngleDeg);
		}
	}
	if (bDisplayCacheValid && Phase == CachedDayPhase)
	{
		return;
	}
	CachedDayPhase = Phase;
	FString PhaseStr = TEXT("Day");
	switch (Phase)
	{
	case EMurimDayPhase::Dawn:
		PhaseStr = TEXT("Dawn");
		break;
	case EMurimDayPhase::Dusk:
		PhaseStr = TEXT("Dusk");
		break;
	case EMurimDayPhase::Night:
		PhaseStr = TEXT("Night");
		break;
	case EMurimDayPhase::Day:
	default:
		break;
	}
	if (DayPhaseLabelText)
	{
		DayPhaseLabelText->SetText(FText::FromString(PhaseStr));
	}
}

void UMurimHudBarWidget::UpdateClockButtonStates(bool bPaused, EMurimClockSpeed ActiveSpeed)
{
	if (bDisplayCacheValid && bPaused == bCachedPaused && ActiveSpeed == CachedActiveSpeed)
	{
		return;
	}
	bCachedPaused = bPaused;
	CachedActiveSpeed = ActiveSpeed;
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const bool bPauseSel = bPaused || (ActiveSpeed == EMurimClockSpeed::Paused);
	ClockStates[0] = bPauseSel ? EMurimControlState::Selected : EMurimControlState::Idle;
	ClockStates[1] = (!bPauseSel && ActiveSpeed == EMurimClockSpeed::Normal) ? EMurimControlState::Selected
	                                                                         : EMurimControlState::Idle;
	ClockStates[2] =
	    (!bPauseSel && ActiveSpeed == EMurimClockSpeed::Fast) ? EMurimControlState::Selected : EMurimControlState::Idle;
	ClockStates[3] = (!bPauseSel && ActiveSpeed == EMurimClockSpeed::Fastest) ? EMurimControlState::Selected
	                                                                          : EMurimControlState::Idle;

	Helper->ApplyInkButtonVisualState(PauseBtn, ClockStates[0], false);
	Helper->ApplyInkButtonVisualState(NormalBtn, ClockStates[1], false);
	Helper->ApplyInkButtonVisualState(FastBtn, ClockStates[2], false);
	Helper->ApplyInkButtonVisualState(FastestBtn, ClockStates[3], false);
}

void UMurimHudBarWidget::ClickPauseButton()
{
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TW->TogglePause();
		}
	}
}

void UMurimHudBarWidget::ClickNormalButton()
{
	ClickSpeedButton(EMurimClockSpeed::Normal);
}

void UMurimHudBarWidget::ClickFastButton()
{
	ClickSpeedButton(EMurimClockSpeed::Fast);
}

void UMurimHudBarWidget::ClickFastestButton()
{
	ClickSpeedButton(EMurimClockSpeed::Fastest);
}

void UMurimHudBarWidget::ClickSpeedButton(EMurimClockSpeed Speed)
{
	if (Speed == EMurimClockSpeed::Paused)
	{
		ClickPauseButton();
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			TW->SetSpeed(Speed);
		}
	}
}

void UMurimHudBarWidget::ClickMenuButton()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->OpenPauseMenu();
		}
	}
}

FString UMurimHudBarWidget::GetCalendarText() const
{
	return CalendarText ? CalendarText->GetText().ToString() : FString();
}

FString UMurimHudBarWidget::GetYearText() const
{
	return FString::FromInt(CachedYear);
}

FString UMurimHudBarWidget::GetSeasonText() const
{
	return CurrentSeasonLabel;
}

FString UMurimHudBarWidget::GetDayText() const
{
	return FString::FromInt(CachedDay);
}

FString UMurimHudBarWidget::GetDayPhaseText() const
{
	return DayPhaseLabelText ? DayPhaseLabelText->GetText().ToString() : TEXT("Day");
}

FString UMurimHudBarWidget::GetWeatherText() const
{
	return WeatherLabelText ? WeatherLabelText->GetText().ToString() : TEXT("Clear");
}

EMurimControlState UMurimHudBarWidget::GetClockButtonState(EMurimClockSpeed Speed) const
{
	const int32 Idx = FMath::Clamp(static_cast<int32>(Speed), 0, 3);
	return ClockStates[Idx];
}

FString UMurimHudBarWidget::GetClockButtonMarker(EMurimClockSpeed Speed) const
{
	const FMurimInkButtonRefs* Target = &NormalBtn;
	if (Speed == EMurimClockSpeed::Paused)
	{
		Target = &PauseBtn;
	}
	else if (Speed == EMurimClockSpeed::Fast)
	{
		Target = &FastBtn;
	}
	else if (Speed == EMurimClockSpeed::Fastest)
	{
		Target = &FastestBtn;
	}
	return Target->StateBadgeText ? Target->StateBadgeText->GetText().ToString() : FString();
}

FMargin UMurimHudBarWidget::GetHudBarPadding() const
{
	return HudBarBorder ? HudBarBorder->GetPadding() : FMargin(0.0f);
}

FVector2D UMurimHudBarWidget::GetDialSizePx() const
{
	return DialSizer ? FVector2D(DialSizer->GetWidthOverride(), DialSizer->GetHeightOverride()) : FVector2D::ZeroVector;
}

bool UMurimHudBarWidget::HasDuplicateSeasonLabelWidget() const
{
	return WidgetTree ? (WidgetTree->FindWidget(TEXT("HudSeasonLabel")) != nullptr) : false;
}

#if !UE_BUILD_SHIPPING
void UMurimHudBarWidget::SetPlaytestClockPreviewState(EMurimControlState State)
{
	bDisplayCacheValid = false;
	if (UMurimUIStyleHelper* Helper = GetStyleHelper())
	{
		Helper->ApplyInkButtonVisualState(NormalBtn, State, false, true);
	}
}
#endif
