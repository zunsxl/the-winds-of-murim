#include "UI/MurimPassTimeModalWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimGameMode.h"
#include "Core/MurimTimeWeatherSubsystem.h"
#include "Engine/World.h"
#include "MurimClockModel.h"

namespace
{
const TCHAR* DayPhaseLabel(EMurimDayPhase Phase)
{
	static const TCHAR* PhaseNames[4] = {TEXT("Dawn"), TEXT("Day"), TEXT("Dusk"), TEXT("Night")};
	return PhaseNames[FMath::Clamp(static_cast<int32>(Phase), 0, 3)];
}

FString FormatClockDateTime(const FMurimClockModel& Clock)
{
	static const TCHAR* SeasonNames[4] = {TEXT("Spring"), TEXT("Summer"), TEXT("Autumn"), TEXT("Winter")};
	const int32 SIdx = FMath::Clamp(static_cast<int32>(Clock.GetSeason()), 0, 3);
	const int32 TotalMinutes = FMath::FloorToInt(Clock.GetNormalizedTimeOfDay() * 1440.0 + 1e-4) % 1440;
	const int32 Hour24 = TotalMinutes / 60;
	const int32 Minute = TotalMinutes % 60;
	return FString::Printf(TEXT("Year %d \u00B7 %s \u00B7 Day %d  \u2014  %02d:%02d (%s)"), Clock.GetYear(),
	                       SeasonNames[SIdx], Clock.GetDayOfSeason(), Hour24, Minute,
	                       DayPhaseLabel(Clock.GetDayPhase()));
}

USizeBox* BuildPassTimeDialBlock(UWidgetTree* Tree, UMurimUIStyleHelper* Helper, const FMurimUIThemeConfig& Theme,
                                 TObjectPtr<UImage>& OutDialImage)
{
	USizeBox* DialSizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PassTimeDialSizer"));
	DialSizer->SetWidthOverride(176.0f);
	DialSizer->SetHeightOverride(176.0f);

	UOverlay* DialOverlay = Tree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PassTimeDialOverlay"));
	DialSizer->AddChild(DialOverlay);

	OutDialImage = Tree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("PassTimeDialImage"));
	if (UOverlaySlot* DialImgSlot = DialOverlay->AddChildToOverlay(OutDialImage))
	{
		DialImgSlot->SetHorizontalAlignment(HAlign_Fill);
		DialImgSlot->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* DialPhaseText =
	    Helper->ConstructStyledText(Tree, TEXT("PassTimeDialPhaseLabel"), TEXT("Day"), Theme.BodyHudPt, false);
	DialPhaseText->SetJustification(ETextJustify::Center);
	DialPhaseText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	if (UOverlaySlot* PhaseSlot = DialOverlay->AddChildToOverlay(DialPhaseText))
	{
		PhaseSlot->SetHorizontalAlignment(HAlign_Center);
		PhaseSlot->SetVerticalAlignment(VAlign_Center);
	}
	return DialSizer;
}
} // namespace

UMurimPassTimeModalWidget::UMurimPassTimeModalWidget(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
	bConsumesModalPointer = true;
	SetVisibility(ESlateVisibility::Visible);
}

void UMurimPassTimeModalWidget::BuildHeaderAndStatusSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper,
                                                            const FMurimUIThemeConfig& Theme)
{
	HeaderText = Helper->ConstructStyledText(WidgetTree, TEXT("PassTimeHeader"), Theme.PassTimeTitleLabel.ToUpper(),
	                                         Theme.DisplayModalHeaderPt, true);
	if (UVerticalBoxSlot* HeadSlot = Stack->AddChildToVerticalBox(HeaderText))
	{
		HeadSlot->SetHorizontalAlignment(HAlign_Center);
		HeadSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 4.0f));
	}

	CurrentTimeText =
	    Helper->ConstructStyledText(WidgetTree, TEXT("PassTimeCurrentText"),
		                            TEXT("Year 1 \u00B7 Spring \u00B7 Day 1  \u2014  08:00 (Day)"), Theme.BodyHudPt);
	CurrentTimeText->SetJustification(ETextJustify::Center);
	if (UVerticalBoxSlot* CurSlot = Stack->AddChildToVerticalBox(CurrentTimeText))
	{
		CurSlot->SetHorizontalAlignment(HAlign_Center);
		CurSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 2.0f));
	}

	PreviewTargetText = Helper->ConstructStyledText(
	    WidgetTree, TEXT("PassTimePreviewText"),
	    TEXT("Advances to: Year 1 \u00B7 Spring \u00B7 Day 2  \u2014  05:00 (Dawn)"), Theme.BodySmallPt);
	PreviewTargetText->SetJustification(ETextJustify::Center);
	PreviewTargetText->SetColorAndOpacity(FSlateColor(Theme.BronzeGoldHighlight));
	if (UVerticalBoxSlot* PrevSlot = Stack->AddChildToVerticalBox(PreviewTargetText))
	{
		PrevSlot->SetHorizontalAlignment(HAlign_Center);
		PrevSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 6.0f));
	}

	UImage* DividerPtr = nullptr;
	DividerSizer = Helper->ConstructDividerLine(WidgetTree, TEXT("PassTimeDivider"), 540.0f, &DividerPtr);
	DividerImage = DividerPtr;
	if (UVerticalBoxSlot* DivSlot = Stack->AddChildToVerticalBox(DividerSizer))
	{
		DivSlot->SetHorizontalAlignment(HAlign_Center);
		DivSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	}

	// ART-029 (Owner Pick 8C Bronze Seal): Broad centered four-phase dial above hour selector and 2x3 presets
	USizeBox* DialSizer = BuildPassTimeDialBlock(WidgetTree, Helper, Theme, PassTimeDialImage);
	if (UVerticalBoxSlot* DialBoxSlot = Stack->AddChildToVerticalBox(DialSizer))
	{
		DialBoxSlot->SetHorizontalAlignment(HAlign_Center);
		DialBoxSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));
	}
}

void UMurimPassTimeModalWidget::BuildCustomHoursSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	UHorizontalBox* CustomRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PassTimeCustomRow"));
	UTextBlock* CustomPrompt =
	    Helper->ConstructStyledText(WidgetTree, TEXT("CustomHoursPrompt"), TEXT("Custom Skip:"), BodyPt);
	if (UHorizontalBoxSlot* LabSlot = CustomRow->AddChildToHorizontalBox(CustomPrompt))
	{
		LabSlot->SetVerticalAlignment(VAlign_Center);
		LabSlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));
	}

	HoursMinusBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassHoursMinusBtn"), TEXT("-"), BodyPt);
	CustomHoursValueText =
	    Helper->ConstructStyledText(WidgetTree, TEXT("CustomHoursValueText"), TEXT("+2 Hours"), BodyPt);
	CustomHoursValueText->SetJustification(ETextJustify::Center);
	HoursPlusBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassHoursPlusBtn"), TEXT("+"), BodyPt);
	UseCustomHoursBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassUseCustomBtn"), TEXT("Advance Hours"), BodyPt);

	CustomRow->AddChildToHorizontalBox(HoursMinusBtn.OuterFrame);
	if (UHorizontalBoxSlot* ValSlot = CustomRow->AddChildToHorizontalBox(CustomHoursValueText))
	{
		ValSlot->SetPadding(FMargin(12.0f, 0.0f));
		ValSlot->SetVerticalAlignment(VAlign_Center);
	}
	CustomRow->AddChildToHorizontalBox(HoursPlusBtn.OuterFrame);
	if (UHorizontalBoxSlot* UseSlot = CustomRow->AddChildToHorizontalBox(UseCustomHoursBtn.OuterFrame))
	{
		UseSlot->SetPadding(FMargin(14.0f, 0.0f, 0.0f, 0.0f));
	}
	if (UVerticalBoxSlot* CustomBoxSlot = Stack->AddChildToVerticalBox(CustomRow))
	{
		CustomBoxSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));
		CustomBoxSlot->SetHorizontalAlignment(HAlign_Center);
	}
}

void UMurimPassTimeModalWidget::BuildPresetsAndFooterSection(UVerticalBox* Stack, UMurimUIStyleHelper* Helper,
                                                             int32 BodyPt)
{
	NextDawnBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassNextDawnBtn"), TEXT("Next Dawn"), BodyPt);
	NextDayBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassNextDayBtn"), TEXT("Next Day"), BodyPt);
	NextDuskBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassNextDuskBtn"), TEXT("Next Dusk"), BodyPt);
	NextNightBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassNextNightBtn"), TEXT("Next Night"), BodyPt);
	PlusOneDayBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassPlusOneDayBtn"), TEXT("+1 Day"), BodyPt);
	NextSeasonBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassNextSeasonBtn"), TEXT("Next Season"), BodyPt);

	const FMurimInkButtonRefs* Rows[2][3] = {
	    {&NextDawnBtn, &NextDayBtn, &NextDuskBtn},
	    {&NextNightBtn, &PlusOneDayBtn, &NextSeasonBtn},
	};
	static const TCHAR* RowNames[2] = {TEXT("PresetRow1"), TEXT("PresetRow2")};
	for (int32 RowIdx = 0; RowIdx < 2; ++RowIdx)
	{
		UHorizontalBox* Row =
		    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowNames[RowIdx]);
		for (int32 ColIdx = 0; ColIdx < 3; ++ColIdx)
		{
			if (UHorizontalBoxSlot* BtnSlot = Row->AddChildToHorizontalBox(Rows[RowIdx][ColIdx]->OuterFrame))
			{
				BtnSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
				BtnSlot->SetPadding(FMargin(4.0f, 0.0f));
			}
		}
		if (UVerticalBoxSlot* RowSlot = Stack->AddChildToVerticalBox(Row))
		{
			RowSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, RowIdx == 0 ? 8.0f : 12.0f));
			RowSlot->SetHorizontalAlignment(HAlign_Fill);
		}
	}

	UHorizontalBox* FooterRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PassTimeFooterRow"));
	ConfirmBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassTimeConfirmBtn"), TEXT("Confirm"), BodyPt);
	CancelBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PassTimeCancelBtn"), TEXT("Cancel"), BodyPt);
	if (UHorizontalBoxSlot* CancSlot = FooterRow->AddChildToHorizontalBox(CancelBtn.OuterFrame))
	{
		CancSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		CancSlot->SetPadding(FMargin(0.0f, 0.0f, 6.0f, 0.0f));
	}
	if (UHorizontalBoxSlot* ConfSlot = FooterRow->AddChildToHorizontalBox(ConfirmBtn.OuterFrame))
	{
		ConfSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		ConfSlot->SetPadding(FMargin(6.0f, 0.0f, 0.0f, 0.0f));
	}
	if (UVerticalBoxSlot* FootSlot = Stack->AddChildToVerticalBox(FooterRow))
	{
		FootSlot->SetHorizontalAlignment(HAlign_Fill);
	}
}

void UMurimPassTimeModalWidget::BindButtonHandlers()
{
	if (HoursMinusBtn.Button)
	{
		HoursMinusBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleDecreaseHours);
	}
	if (HoursPlusBtn.Button)
	{
		HoursPlusBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleIncreaseHours);
	}
	if (UseCustomHoursBtn.Button)
	{
		UseCustomHoursBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleSelectCustomHours);
	}
	if (NextDawnBtn.Button)
	{
		NextDawnBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleNextDawn);
	}
	if (NextDayBtn.Button)
	{
		NextDayBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleNextDay);
	}
	if (NextDuskBtn.Button)
	{
		NextDuskBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleNextDusk);
	}
	if (NextNightBtn.Button)
	{
		NextNightBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleNextNight);
	}
	if (PlusOneDayBtn.Button)
	{
		PlusOneDayBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandlePlusOneDay);
	}
	if (NextSeasonBtn.Button)
	{
		NextSeasonBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::HandleNextSeason);
	}
	if (ConfirmBtn.Button)
	{
		ConfirmBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::ClickConfirm);
	}
	if (CancelBtn.Button)
	{
		CancelBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPassTimeModalWidget::ClickCancel);
	}
}

void UMurimPassTimeModalWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();

	UOverlay* RootOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PassTimeRootOverlay"));
	WidgetTree->RootWidget = RootOverlay;

	DimBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PassTimeDimBackdrop"));
	DimBackdrop->SetVisibility(ESlateVisibility::Visible);
	if (UOverlaySlot* BgSlot = RootOverlay->AddChildToOverlay(DimBackdrop))
	{
		BgSlot->SetHorizontalAlignment(HAlign_Fill);
		BgSlot->SetVerticalAlignment(VAlign_Fill);
	}

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PassTimeModalSizer"));
	Sizer->SetWidthOverride(640.0f);
	if (UOverlaySlot* ModalSlot = RootOverlay->AddChildToOverlay(Sizer))
	{
		ModalSlot->SetHorizontalAlignment(HAlign_Center);
		ModalSlot->SetVerticalAlignment(VAlign_Center);
	}

	ModalFrameBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PassTimeModalFrame"));
	ModalFrameBorder->SetPadding(FMargin(32.0f, 22.0f, 32.0f, 32.0f));
	Sizer->AddChild(ModalFrameBorder);

	UVerticalBox* Stack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PassTimeStack"));
	ModalFrameBorder->SetContent(Stack);

	BuildHeaderAndStatusSection(Stack, Helper, Theme);
	BuildCustomHoursSection(Stack, Helper, Theme.BodyHudPt);
	BuildPresetsAndFooterSection(Stack, Helper, Theme.BodyHudPt);
	BindButtonHandlers();
}

void UMurimPassTimeModalWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (DimBackdrop)
	{
		FSlateBrush DimBrush;
		DimBrush.DrawAs = ESlateBrushDrawType::Box;
		DimBrush.TintColor =
		    FSlateColor(FLinearColor(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 0.65f));
		DimBackdrop->SetBrush(DimBrush);
	}
	if (ModalFrameBorder)
	{
		ModalFrameBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.ModalFramePath, Theme.ModalFrameMargin,
		                                                      Theme.PanelSlate, Theme.BronzeGold, 2.0f));
	}
	if (PassTimeDialImage)
	{
		PassTimeDialImage->SetDesiredSizeOverride(FVector2D(176.0f, 176.0f));
		if (Helper->ResolveTexture(Theme.PassTimeDialPath))
		{
			PassTimeDialImage->SetBrush(
			    Helper->MakeImageBrush(Theme.PassTimeDialPath, FVector2D(176.0, 176.0), FLinearColor::White));
		}
		else
		{
			PassTimeDialImage->SetBrush(Helper->MakeNineSliceBrush(Theme.PassTimeDialPath, FMargin(0.125f),
			                                                       Theme.HoverSlate, Theme.BronzeGold, 1.5f));
		}
	}
	if (DividerImage)
	{
		DividerImage->SetBrush(
		    Helper->MakeImageBrush(Theme.DividerLinePath, FVector2D(540.0, 18.0), FLinearColor::White));
	}
	Helper->ApplyInkButtonVisualState(HoursMinusBtn, EMurimControlState::Idle, false);
	Helper->ApplyInkButtonVisualState(HoursPlusBtn, EMurimControlState::Idle, false);
	Helper->ApplyInkButtonVisualState(ConfirmBtn, EMurimControlState::Idle, true);
	Helper->ApplyInkButtonVisualState(CancelBtn, EMurimControlState::Idle, false);
	RefreshSelectionStyles();
}

void UMurimPassTimeModalWidget::NativeConstruct()
{
	Super::NativeConstruct();
	BindButtonHandlers();
	RefreshFromTimeWeather();
}

void UMurimPassTimeModalWidget::NativeDestruct()
{
	UButton* Buttons[] = {
	    HoursMinusBtn.Button, HoursPlusBtn.Button, UseCustomHoursBtn.Button, NextDawnBtn.Button,
	    NextDayBtn.Button,    NextDuskBtn.Button,  NextNightBtn.Button,      PlusOneDayBtn.Button,
	    NextSeasonBtn.Button, ConfirmBtn.Button,   CancelBtn.Button,
	};
	for (UButton* Btn : Buttons)
	{
		if (Btn)
		{
			Btn->OnClicked.RemoveAll(this);
		}
	}
	Super::NativeDestruct();
}

void UMurimPassTimeModalWidget::RefreshFromTimeWeather()
{
	if (CustomHoursValueText)
	{
		CustomHoursValueText->SetText(FText::FromString(FString::Printf(
		    TEXT("+%d %s"), SelectedCustomHours, (SelectedCustomHours == 1) ? TEXT("Hour") : TEXT("Hours"))));
	}
	if (const UWorld* World = GetWorld())
	{
		if (const UMurimTimeWeatherSubsystem* TW = World->GetSubsystem<UMurimTimeWeatherSubsystem>())
		{
			if (CurrentTimeText)
			{
				CurrentTimeText->SetText(FText::FromString(FormatClockDateTime(TW->GetClockModel())));
			}
			if (UTextBlock* DialPhaseText =
			        WidgetTree ? Cast<UTextBlock>(WidgetTree->FindWidget(TEXT("PassTimeDialPhaseLabel"))) : nullptr)
			{
				DialPhaseText->SetText(FText::FromString(DayPhaseLabel(TW->GetClockModel().GetDayPhase())));
			}
		}
	}
	RefreshSelectionStyles();
	UpdatePreviewText();
}

void UMurimPassTimeModalWidget::RefreshSelectionStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	struct FPresetMap
	{
		EMurimPassTimePreset Preset;
		const FMurimInkButtonRefs* Btn;
	};
	const FPresetMap Map[] = {
	    {EMurimPassTimePreset::CustomHours, &UseCustomHoursBtn},
	    {EMurimPassTimePreset::NextDawn, &NextDawnBtn},
	    {EMurimPassTimePreset::NextDay, &NextDayBtn},
	    {EMurimPassTimePreset::NextDusk, &NextDuskBtn},
	    {EMurimPassTimePreset::NextNight, &NextNightBtn},
	    {EMurimPassTimePreset::PlusOneDay, &PlusOneDayBtn},
	    {EMurimPassTimePreset::NextSeason, &NextSeasonBtn},
	};
	for (const FPresetMap& Entry : Map)
	{
		Helper->ApplyInkButtonVisualState(
		    *Entry.Btn, (SelectedPreset == Entry.Preset) ? EMurimControlState::Selected : EMurimControlState::Idle,
		    false);
	}
}

void UMurimPassTimeModalWidget::UpdatePreviewText()
{
	if (!PreviewTargetText)
	{
		return;
	}
	const UWorld* World = GetWorld();
	const UMurimTimeWeatherSubsystem* TW = World ? World->GetSubsystem<UMurimTimeWeatherSubsystem>() : nullptr;
	if (!TW)
	{
		return;
	}
	FMurimClockModel PreviewClock = TW->GetClockModel();
	const uint64 DeltaTicks = PreviewClock.ComputePassTimeDeltaTicks(SelectedPreset, SelectedCustomHours);
	PreviewClock.AdvanceByTicks(DeltaTicks);
	PreviewTargetText->SetText(
	    FText::FromString(FString::Printf(TEXT("Advances to: %s"), *FormatClockDateTime(PreviewClock))));
}

void UMurimPassTimeModalWidget::SelectPreset(EMurimPassTimePreset Preset)
{
	SelectedPreset = Preset;
	RefreshSelectionStyles();
	UpdatePreviewText();
}

void UMurimPassTimeModalWidget::SelectCustomHours(int32 Hours)
{
	SelectedCustomHours = FMath::Clamp(Hours, 1, 24);
	SelectedPreset = EMurimPassTimePreset::CustomHours;
	RefreshFromTimeWeather();
}

void UMurimPassTimeModalWidget::IncrementCustomHours(int32 Delta)
{
	SelectCustomHours(SelectedCustomHours + Delta);
}

void UMurimPassTimeModalWidget::ClickConfirm()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->RequestPassTimeJump(SelectedPreset, SelectedCustomHours);
		}
	}
}

void UMurimPassTimeModalWidget::ClickCancel()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->ClosePassTimeModal();
		}
	}
}

void UMurimPassTimeModalWidget::HandleDecreaseHours()
{
	IncrementCustomHours(-1);
}
void UMurimPassTimeModalWidget::HandleIncreaseHours()
{
	IncrementCustomHours(+1);
}
void UMurimPassTimeModalWidget::HandleSelectCustomHours()
{
	SelectPreset(EMurimPassTimePreset::CustomHours);
}
void UMurimPassTimeModalWidget::HandleNextDawn()
{
	SelectPreset(EMurimPassTimePreset::NextDawn);
}
void UMurimPassTimeModalWidget::HandleNextDay()
{
	SelectPreset(EMurimPassTimePreset::NextDay);
}
void UMurimPassTimeModalWidget::HandleNextDusk()
{
	SelectPreset(EMurimPassTimePreset::NextDusk);
}
void UMurimPassTimeModalWidget::HandleNextNight()
{
	SelectPreset(EMurimPassTimePreset::NextNight);
}
void UMurimPassTimeModalWidget::HandlePlusOneDay()
{
	SelectPreset(EMurimPassTimePreset::PlusOneDay);
}
void UMurimPassTimeModalWidget::HandleNextSeason()
{
	SelectPreset(EMurimPassTimePreset::NextSeason);
}

FString UMurimPassTimeModalWidget::GetCurrentReadoutText() const
{
	return CurrentTimeText ? CurrentTimeText->GetText().ToString() : FString();
}

FString UMurimPassTimeModalWidget::GetPreviewReadoutText() const
{
	return PreviewTargetText ? PreviewTargetText->GetText().ToString() : FString();
}

const FMurimInkButtonRefs& UMurimPassTimeModalWidget::GetPresetButtonRefs(EMurimPassTimePreset Preset) const
{
	switch (Preset)
	{
	case EMurimPassTimePreset::CustomHours:
		return UseCustomHoursBtn;
	case EMurimPassTimePreset::NextDay:
		return NextDayBtn;
	case EMurimPassTimePreset::NextDusk:
		return NextDuskBtn;
	case EMurimPassTimePreset::NextNight:
		return NextNightBtn;
	case EMurimPassTimePreset::PlusOneDay:
		return PlusOneDayBtn;
	case EMurimPassTimePreset::NextSeason:
		return NextSeasonBtn;
	case EMurimPassTimePreset::NextDawn:
	default:
		return NextDawnBtn;
	}
}

#if !UE_BUILD_SHIPPING
void UMurimPassTimeModalWidget::SetPlaytestControlPreviewState(EMurimControlType ControlType, EMurimControlState State)
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	if (!Helper)
	{
		return;
	}
	if (ControlType == EMurimControlType::PassTimePreset)
	{
		Helper->ApplyInkButtonVisualState(NextDawnBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(NextDayBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(NextDuskBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(NextNightBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(PlusOneDayBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(NextSeasonBtn, State, false, true);
	}
	else if (ControlType == EMurimControlType::ActionButton)
	{
		Helper->ApplyInkButtonVisualState(ConfirmBtn, State, true, true);
		Helper->ApplyInkButtonVisualState(CancelBtn, State, false, true);
	}
}
#endif
