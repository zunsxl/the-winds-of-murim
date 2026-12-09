#include "UI/MurimSettingsModalWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/Button.h"
#include "Components/CheckBox.h"
#include "Components/ComboBoxString.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScrollBox.h"
#include "Components/ScrollBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WidgetSwitcher.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"
#include "Settings/MurimUserSettings.h"

namespace
{
	FString FormatResolutionLabel(int32 W, int32 H)
	{
		return FString::Printf(TEXT("%d\u00D7%d"), W, H);
	}

	bool TryParseResolutionLabel(const FString& Label, int32& OutW, int32& OutH)
	{
		FString Left;
		FString Right;
		if (!Label.Split(TEXT("\u00D7"), &Left, &Right) && !Label.Split(TEXT("x"), &Left, &Right))
		{
			return false;
		}
		return LexTryParseString(OutW, *Left.TrimStartAndEnd())
			&& LexTryParseString(OutH, *Right.TrimStartAndEnd())
			&& OutW >= 1280
			&& OutH >= 720;
	}

	FString WindowModeToLabel(EMurimWindowModeOption Mode)
	{
		switch (Mode)
		{
			case EMurimWindowModeOption::Fullscreen:
				return TEXT("Fullscreen");
			case EMurimWindowModeOption::Windowed:
				return TEXT("Windowed");
			case EMurimWindowModeOption::BorderlessWindowed:
			default:
				return TEXT("Borderless Windowed");
		}
	}

	EMurimWindowModeOption LabelToWindowMode(const FString& Label)
	{
		if (Label == TEXT("Fullscreen"))
		{
			return EMurimWindowModeOption::Fullscreen;
		}
		if (Label == TEXT("Windowed"))
		{
			return EMurimWindowModeOption::Windowed;
		}
		return EMurimWindowModeOption::BorderlessWindowed;
	}

	UHorizontalBox* MakeSettingRow(UWidgetTree* Tree, UVerticalBox* Parent, FName Name, const FString& Label, UMurimUIStyleHelper* Helper)
	{
		UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
		UTextBlock* LabelTxt = Helper->ConstructStyledText(Tree, FName(*(Name.ToString() + TEXT("_Label"))), Label, Helper->GetTheme().BodyHudPt);
		if (UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(LabelTxt))
		{
			LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			LabelSlot->SetVerticalAlignment(VAlign_Center);
		}
		if (UVerticalBoxSlot* VSlot = Parent->AddChildToVerticalBox(Row))
		{
			VSlot->SetPadding(FMargin(0.0f, 8.0f));
			VSlot->SetHorizontalAlignment(HAlign_Fill);
		}
		return Row;
	}

	UBorder* MakeKeycapBadge(UWidgetTree* Tree, UMurimUIStyleHelper* Helper, int32 Idx, const FString& Keycap, int32 SmallPt)
	{
		UBorder* KeyBadge = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(*FString::Printf(TEXT("CtrlBadge_%d"), Idx)));
		KeyBadge->SetPadding(FMargin(14.0f, 4.0f));
		const FMargin KeycapMargin = Helper->DidLoadFromDisk()
			? Helper->GetTheme().KeycapBadgeMargin
			: FMargin(0.10f);
		FSlateBrush KeycapBrush = Helper->MakeNineSliceBrush(
			Helper->GetTheme().KeycapBadgePath,
			KeycapMargin,
			Helper->GetTheme().PressedInk,
			Helper->GetTheme().BronzeGold,
			1.0f);
		KeycapBrush.Margin = KeycapMargin;
		KeyBadge->SetBrush(KeycapBrush);
		UTextBlock* KeyText = Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlKey_%d"), Idx)), Keycap, SmallPt);
		KeyText->SetJustification(ETextJustify::Center);
		if (UBorderSlot* BadgeSlot = Cast<UBorderSlot>(KeyBadge->SetContent(KeyText)))
		{
			BadgeSlot->SetHorizontalAlignment(HAlign_Center);
			BadgeSlot->SetVerticalAlignment(VAlign_Center);
		}
		return KeyBadge;
	}

	USizeBox* MakeControlsRefRow(UWidgetTree* Tree, UMurimUIStyleHelper* Helper, int32 Idx, const FMurimControlsRefRow& Info, int32 SmallPt)
	{
		USizeBox* RowSizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CtrlRowSizer_%d"), Idx)));
		RowSizer->SetHeightOverride(40.0f);
		UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), FName(*FString::Printf(TEXT("CtrlRow_%d"), Idx)));
		if (USizeBoxSlot* RowBoxSlot = Cast<USizeBoxSlot>(RowSizer->AddChild(Row)))
		{
			RowBoxSlot->SetHorizontalAlignment(HAlign_Fill);
			RowBoxSlot->SetVerticalAlignment(VAlign_Center);
		}

		USizeBox* BadgeSizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CtrlBadgeSizer_%d"), Idx)));
		BadgeSizer->SetWidthOverride(228.0f);
		BadgeSizer->SetMinDesiredWidth(228.0f);
		BadgeSizer->SetHeightOverride(32.0f);
		if (USizeBoxSlot* BadgeBoxSlot = Cast<USizeBoxSlot>(BadgeSizer->AddChild(MakeKeycapBadge(Tree, Helper, Idx, Info.Keycap, SmallPt))))
		{
			BadgeBoxSlot->SetHorizontalAlignment(HAlign_Fill);
			BadgeBoxSlot->SetVerticalAlignment(VAlign_Fill);
		}
		if (UHorizontalBoxSlot* KeySlot = Row->AddChildToHorizontalBox(BadgeSizer))
		{
			KeySlot->SetPadding(FMargin(0.0f, 2.0f, 14.0f, 2.0f));
			KeySlot->SetVerticalAlignment(VAlign_Center);
		}

		UTextBlock* ActText = Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlAct_%d"), Idx)), Info.ActionLabel, SmallPt);
		if (UHorizontalBoxSlot* ActSlot = Row->AddChildToHorizontalBox(ActText))
		{
			ActSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			ActSlot->SetVerticalAlignment(VAlign_Center);
		}
		UTextBlock* CtxText = Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlCtx_%d"), Idx)), Info.ContextLabel, SmallPt);
		CtxText->SetColorAndOpacity(FSlateColor(Helper->GetTheme().BronzeGold));
		if (UHorizontalBoxSlot* CtxSlot = Row->AddChildToHorizontalBox(CtxText))
		{
			CtxSlot->SetPadding(FMargin(8.0f, 0.0f, 12.0f, 0.0f));
			CtxSlot->SetVerticalAlignment(VAlign_Center);
		}
		return RowSizer;
	}
}

UMurimSettingsModalWidget::UMurimSettingsModalWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bConsumesModalPointer = true;
	SetVisibility(ESlateVisibility::Visible);
}

void UMurimSettingsModalWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const int32 BodyPt = Helper->GetTheme().BodyHudPt;

	UOverlay* RootOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("SettingsRootOverlay"));
	WidgetTree->RootWidget = RootOverlay;

	DimBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SettingsDimBackdrop"));
	DimBackdrop->SetVisibility(ESlateVisibility::Visible);
	if (UOverlaySlot* BgSlot = RootOverlay->AddChildToOverlay(DimBackdrop))
	{
		BgSlot->SetHorizontalAlignment(HAlign_Fill);
		BgSlot->SetVerticalAlignment(VAlign_Fill);
	}

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("SettingsModalSizer"));
	Sizer->SetWidthOverride(760.0f);
	Sizer->SetMaxDesiredHeight(636.0f);
	if (UOverlaySlot* ModalSlot = RootOverlay->AddChildToOverlay(Sizer))
	{
		ModalSlot->SetHorizontalAlignment(HAlign_Center);
		ModalSlot->SetVerticalAlignment(VAlign_Center);
	}

	ModalFrameBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SettingsModalFrame"));
	ModalFrameBorder->SetPadding(FMargin(36.0f, 28.0f, 36.0f, 30.0f));
	Sizer->AddChild(ModalFrameBorder);

	UVerticalBox* RootStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SettingsStack"));
	ModalFrameBorder->SetContent(RootStack);

	HeaderText = Helper->ConstructStyledText(WidgetTree, TEXT("SettingsHeader"), TEXT("SETTINGS & CONTROLS"), Helper->GetTheme().DisplayModalHeaderPt, true);
	UImage* DividerPtr = nullptr;
	DividerSizer = Helper->ConstructDividerLine(WidgetTree, TEXT("SettingsDivider"), 660.0f, &DividerPtr);
	DividerImage = DividerPtr;
	BuildTabsRow(RootStack, Helper, BodyPt);
	TabSwitcher = WidgetTree->ConstructWidget<UWidgetSwitcher>(UWidgetSwitcher::StaticClass(), TEXT("SettingsTabSwitcher"));
	if (UVerticalBoxSlot* SwitchSlot = RootStack->AddChildToVerticalBox(TabSwitcher))
	{
		SwitchSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		SwitchSlot->SetPadding(FMargin(0.0f, 8.0f));
	}
	BuildDisplayTab(TabSwitcher, Helper, BodyPt);
	BuildCameraTab(TabSwitcher, Helper, BodyPt);
	BuildControlsTab(TabSwitcher, Helper, Helper->GetTheme().BodySmallPt);

	BackBtn = Helper->ConstructInkButton(WidgetTree, TEXT("SettingsBackBtn"), TEXT("Back"), BodyPt);
	if (UVerticalBoxSlot* BackSlot = RootStack->AddChildToVerticalBox(BackBtn.OuterFrame))
	{
		BackSlot->SetHorizontalAlignment(HAlign_Right);
		BackSlot->SetPadding(FMargin(0.0f, 10.0f, 6.0f, 4.0f));
	}
}

void UMurimSettingsModalWidget::BuildTabsRow(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	if (UVerticalBoxSlot* HeadSlot = RootStack->AddChildToVerticalBox(HeaderText))
	{
		HeadSlot->SetHorizontalAlignment(HAlign_Center);
		HeadSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	}
	if (UVerticalBoxSlot* DivSlot = RootStack->AddChildToVerticalBox(DividerSizer))
	{
		DivSlot->SetHorizontalAlignment(HAlign_Center);
		DivSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));
	}
	UHorizontalBox* TabsRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsTabsRow"));
	TabDisplayBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabDisplayBtn"), TEXT("Display"), BodyPt);
	TabCameraBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabCameraBtn"), TEXT("Camera"), BodyPt);
	TabControlsBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabControlsBtn"), TEXT("Controls Reference"), BodyPt);

	const FMurimInkButtonRefs* Tabs[] = {&TabDisplayBtn, &TabCameraBtn, &TabControlsBtn};
	for (const FMurimInkButtonRefs* Tab : Tabs)
	{
		if (UHorizontalBoxSlot* TabSlot = TabsRow->AddChildToHorizontalBox(Tab->OuterFrame))
		{
			TabSlot->SetPadding(FMargin(4.0f, 0.0f));
		}
	}
	if (UVerticalBoxSlot* TabsSlot = RootStack->AddChildToVerticalBox(TabsRow))
	{
		TabsSlot->SetHorizontalAlignment(HAlign_Center);
		TabsSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	}
}

void UMurimSettingsModalWidget::BuildDisplayTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("DisplayTabBox"));
	Switcher->AddChild(Box);

	UHorizontalBox* ModeRow = MakeSettingRow(WidgetTree, Box, TEXT("WindowModeRow"), TEXT("Window Mode"), Helper);
	WindowModeCombo = WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("WindowModeCombo"));
	WindowModeCombo->AddOption(TEXT("Fullscreen"));
	WindowModeCombo->AddOption(TEXT("Borderless Windowed"));
	WindowModeCombo->AddOption(TEXT("Windowed"));
	ModeRow->AddChildToHorizontalBox(WindowModeCombo);

	UHorizontalBox* ResRow = MakeSettingRow(WidgetTree, Box, TEXT("ResolutionRow"), TEXT("Resolution"), Helper);
	ResolutionStateLabel = Helper->ConstructStyledText(WidgetTree, TEXT("ResolutionStateLabel"), TEXT(""), Helper->GetTheme().BodySmallPt);
	if (UHorizontalBoxSlot* StateSlot = ResRow->AddChildToHorizontalBox(ResolutionStateLabel))
	{
		StateSlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
		StateSlot->SetVerticalAlignment(VAlign_Center);
	}
	ResolutionCombo = WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("ResolutionCombo"));
	ResRow->AddChildToHorizontalBox(ResolutionCombo);
	PopulateResolutionOptions();

	UHorizontalBox* VSyncRow = MakeSettingRow(WidgetTree, Box, TEXT("VSyncRow"), TEXT("VSync"), Helper);
	VSyncCheckbox = WidgetTree->ConstructWidget<UCheckBox>(UCheckBox::StaticClass(), TEXT("VSyncCheckbox"));
	VSyncStatusText = Helper->ConstructStyledText(WidgetTree, TEXT("VSyncStatusText"), TEXT("ON"), BodyPt);
	VSyncRow->AddChildToHorizontalBox(VSyncCheckbox);
	if (UHorizontalBoxSlot* VSlot = VSyncRow->AddChildToHorizontalBox(VSyncStatusText))
	{
		VSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
		VSlot->SetVerticalAlignment(VAlign_Center);
	}

	ApplyBtn = Helper->ConstructInkButton(WidgetTree, TEXT("DisplayApplyBtn"), TEXT("Apply"), BodyPt);
	if (UVerticalBoxSlot* ApplySlot = Box->AddChildToVerticalBox(ApplyBtn.OuterFrame))
	{
		ApplySlot->SetHorizontalAlignment(HAlign_Right);
		ApplySlot->SetPadding(FMargin(0.0f, 16.0f, 0.0f, 0.0f));
	}
}

void UMurimSettingsModalWidget::BuildCameraTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("CameraTabBox"));
	Switcher->AddChild(Box);

	UHorizontalBox* EdgeRow = MakeSettingRow(WidgetTree, Box, TEXT("EdgePanRow"), TEXT("Screen-Edge Panning"), Helper);
	EdgePanCheckbox = WidgetTree->ConstructWidget<UCheckBox>(UCheckBox::StaticClass(), TEXT("EdgePanCheckbox"));
	EdgePanStatusText = Helper->ConstructStyledText(WidgetTree, TEXT("EdgePanStatusText"), TEXT("ON"), BodyPt);
	EdgeRow->AddChildToHorizontalBox(EdgePanCheckbox);
	if (UHorizontalBoxSlot* ESlot = EdgeRow->AddChildToHorizontalBox(EdgePanStatusText))
	{
		ESlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
		ESlot->SetVerticalAlignment(VAlign_Center);
	}

	UHorizontalBox* SensRow = MakeSettingRow(WidgetTree, Box, TEXT("SensitivityRow"), TEXT("Camera Sensitivity"), Helper);
	USizeBox* SliderSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("SensSliderSizer"));
	SliderSizer->SetWidthOverride(220.0f);
	SensitivitySlider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("SensitivitySlider"));
	SensitivitySlider->SetMinValue(0.25f);
	SensitivitySlider->SetMaxValue(2.50f);
	SensitivitySlider->SetStepSize(0.05f);
	SliderSizer->AddChild(SensitivitySlider);
	if (UHorizontalBoxSlot* SSlot = SensRow->AddChildToHorizontalBox(SliderSizer))
	{
		SSlot->SetVerticalAlignment(VAlign_Center);
	}

	SensitivityValueText = Helper->ConstructStyledText(WidgetTree, TEXT("SensitivityValueText"), TEXT("1.00"), BodyPt);
	if (UHorizontalBoxSlot* ValSlot = SensRow->AddChildToHorizontalBox(SensitivityValueText))
	{
		ValSlot->SetPadding(FMargin(10.0f, 0.0f, 0.0f, 0.0f));
		ValSlot->SetVerticalAlignment(VAlign_Center);
	}
}

void UMurimSettingsModalWidget::BuildControlsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 SmallPt)
{
	// Size ScrollBox viewport to exact integer row stride (9 x 40 px = 360 px) so no bottom row slices mid-line.
	USizeBox* ScrollSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("ControlsScrollSizer"));
	ScrollSizer->SetHeightOverride(40.0f * 9.0f);
	Switcher->AddChild(ScrollSizer);

	ControlsScrollBox = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("ControlsScrollBox"));
	ScrollSizer->AddChild(ControlsScrollBox);

	const TArray<FMurimControlsRefRow> Rows = UMurimUIStyleHelper::GetControlsReferenceRows();
	ControlsRowCount = Rows.Num();
	for (int32 Idx = 0; Idx < Rows.Num(); ++Idx)
	{
		USizeBox* RowSizer = MakeControlsRefRow(WidgetTree, Helper, Idx, Rows[Idx], SmallPt);
		if (UScrollBoxSlot* ScrollSlot = Cast<UScrollBoxSlot>(ControlsScrollBox->AddChild(RowSizer)))
		{
			ScrollSlot->SetPadding(FMargin(0.0f));
			ScrollSlot->SetHorizontalAlignment(HAlign_Fill);
		}
	}
}

void UMurimSettingsModalWidget::PopulateResolutionOptions()
{
	if (!ResolutionCombo)
	{
		return;
	}
	ResolutionCombo->ClearOptions();
	SupportedResolutions = UMurimUserSettings::BuildSupported16x9Resolutions();
	if (SupportedResolutions.Num() == 0)
	{
		SupportedResolutions.Add(FIntPoint(1280, 720));
		SupportedResolutions.Add(FIntPoint(1600, 900));
		SupportedResolutions.Add(FIntPoint(1920, 1080));
	}
	for (const FIntPoint& Res : SupportedResolutions)
	{
		ResolutionCombo->AddOption(FormatResolutionLabel(Res.X, Res.Y));
	}
}

void UMurimSettingsModalWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (DimBackdrop)
	{
		FSlateBrush DimBrush;
		DimBrush.DrawAs = ESlateBrushDrawType::Box;
		DimBrush.TintColor = FSlateColor(FLinearColor(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 0.65f));
		DimBackdrop->SetBrush(DimBrush);
	}
	if (ModalFrameBorder)
	{
		ModalFrameBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.ModalFramePath, Theme.ModalFrameMargin, Theme.PanelSlate, Theme.BronzeGold, 2.0f));
	}
	if (HeaderText)
	{
		HeaderText->SetFont(Helper->BuildDisplayFontInfo(Theme.DisplayModalHeaderPt));
		HeaderText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	}
	if (DividerImage)
	{
		DividerImage->SetBrush(Helper->MakeImageBrush(Theme.DividerLinePath, FVector2D(660.0, 18.0), FLinearColor::White));
	}
	if (WindowModeCombo)
	{
		WindowModeCombo->SetWidgetStyle(Helper->BuildComboBoxStyle());
		WindowModeCombo->SetItemStyle(Helper->BuildDropdownRowStyle());
	}
	if (ResolutionCombo)
	{
		ResolutionCombo->SetWidgetStyle(Helper->BuildComboBoxStyle());
		ResolutionCombo->SetItemStyle(Helper->BuildDropdownRowStyle());
	}
	if (VSyncCheckbox)
	{
		VSyncCheckbox->SetWidgetStyle(Helper->BuildCheckboxStyle());
	}
	if (EdgePanCheckbox)
	{
		EdgePanCheckbox->SetWidgetStyle(Helper->BuildCheckboxStyle());
	}
	if (SensitivitySlider)
	{
		SensitivitySlider->SetWidgetStyle(Helper->BuildSliderStyle());
	}
	Helper->ApplyInkButtonVisualState(BackBtn, EMurimControlState::Idle, false);
	SelectTab(ActiveTab);
	RefreshFromSettings();
}

void UMurimSettingsModalWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (TabDisplayBtn.Button)
	{
		TabDisplayBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleTabDisplayClicked);
	}
	if (TabCameraBtn.Button)
	{
		TabCameraBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleTabCameraClicked);
	}
	if (TabControlsBtn.Button)
	{
		TabControlsBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleTabControlsClicked);
	}
	if (ApplyBtn.Button)
	{
		ApplyBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::ClickApplyDisplay);
	}
	if (BackBtn.Button)
	{
		BackBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::ClickBack);
	}
	if (WindowModeCombo)
	{
		WindowModeCombo->OnSelectionChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleWindowModeChanged);
		WindowModeCombo->OnGenerateWidgetEvent.BindDynamic(this, &UMurimSettingsModalWidget::HandleGenerateDropdownItem);
	}
	if (ResolutionCombo)
	{
		ResolutionCombo->OnSelectionChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleResolutionChanged);
		ResolutionCombo->OnGenerateWidgetEvent.BindDynamic(this, &UMurimSettingsModalWidget::HandleGenerateDropdownItem);
	}
	if (VSyncCheckbox)
	{
		VSyncCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleVSyncChanged);
	}
	if (EdgePanCheckbox)
	{
		EdgePanCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleEdgePanChanged);
	}
	if (SensitivitySlider)
	{
		SensitivitySlider->OnValueChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleSensitivityChanged);
	}
	RefreshFromSettings();
}

void UMurimSettingsModalWidget::NativeDestruct()
{
	if (TabDisplayBtn.Button)
	{
		TabDisplayBtn.Button->OnClicked.RemoveAll(this);
	}
	if (TabCameraBtn.Button)
	{
		TabCameraBtn.Button->OnClicked.RemoveAll(this);
	}
	if (TabControlsBtn.Button)
	{
		TabControlsBtn.Button->OnClicked.RemoveAll(this);
	}
	if (ApplyBtn.Button)
	{
		ApplyBtn.Button->OnClicked.RemoveAll(this);
	}
	if (BackBtn.Button)
	{
		BackBtn.Button->OnClicked.RemoveAll(this);
	}
	if (WindowModeCombo)
	{
		WindowModeCombo->OnSelectionChanged.RemoveAll(this);
		WindowModeCombo->OnGenerateWidgetEvent.Unbind();
	}
	if (ResolutionCombo)
	{
		ResolutionCombo->OnSelectionChanged.RemoveAll(this);
		ResolutionCombo->OnGenerateWidgetEvent.Unbind();
	}
	if (VSyncCheckbox)
	{
		VSyncCheckbox->OnCheckStateChanged.RemoveAll(this);
	}
	if (EdgePanCheckbox)
	{
		EdgePanCheckbox->OnCheckStateChanged.RemoveAll(this);
	}
	if (SensitivitySlider)
	{
		SensitivitySlider->OnValueChanged.RemoveAll(this);
	}
	Super::NativeDestruct();
}

void UMurimSettingsModalWidget::RefreshFromSettings()
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	bSuppressUiCallbacks = true;
	PendingWindowMode = Settings->GetWindowMode();
	PendingWidth = Settings->GetResolutionWidth();
	PendingHeight = Settings->GetResolutionHeight();
	bPendingVSync = Settings->IsVSyncEnabled();

	if (WindowModeCombo)
	{
		WindowModeCombo->SetSelectedOption(WindowModeToLabel(PendingWindowMode));
	}
	if (ResolutionCombo)
	{
		const FString ResLabel = FormatResolutionLabel(PendingWidth, PendingHeight);
		if (ResolutionCombo->FindOptionIndex(ResLabel) == INDEX_NONE)
		{
			ResolutionCombo->AddOption(ResLabel);
		}
		ResolutionCombo->SetSelectedOption(ResLabel);
	}
	if (VSyncCheckbox)
	{
		VSyncCheckbox->SetIsChecked(bPendingVSync);
	}
	if (VSyncStatusText)
	{
		VSyncStatusText->SetText(FText::FromString(bPendingVSync ? TEXT("ON") : TEXT("OFF")));
	}
	if (EdgePanCheckbox)
	{
		EdgePanCheckbox->SetIsChecked(Settings->IsScreenEdgePanningEnabled());
	}
	if (EdgePanStatusText)
	{
		EdgePanStatusText->SetText(FText::FromString(Settings->IsScreenEdgePanningEnabled() ? TEXT("ON") : TEXT("OFF")));
	}
	if (SensitivitySlider)
	{
		SensitivitySlider->SetValue(Settings->GetCameraSensitivity());
	}
	if (SensitivityValueText)
	{
		SensitivityValueText->SetText(FText::FromString(FString::Printf(TEXT("%.2f"), Settings->GetCameraSensitivity())));
	}

	bSuppressUiCallbacks = false;
	UpdateDisplayControlStates();
}

void UMurimSettingsModalWidget::UpdateDisplayControlStates()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const bool bResEnabled = IsResolutionDropdownEnabled();
	if (ResolutionCombo)
	{
		ResolutionCombo->SetIsEnabled(bResEnabled);
	}
	if (ResolutionStateLabel)
	{
		const FMurimControlVisualSpec ResSpec = Helper->GetControlVisualSpec(GetResolutionControlState());
		ResolutionStateLabel->SetText(FText::FromString(bResEnabled ? TEXT("") : TEXT("[Native]")));
		ResolutionStateLabel->SetColorAndOpacity(FSlateColor(ResSpec.TextColor));
	}

	const EMurimControlState ApplyState = GetApplyControlState();
	Helper->ApplyInkButtonVisualState(ApplyBtn, ApplyState, false);
}

void UMurimSettingsModalWidget::SelectTab(EMurimSettingsTab Tab)
{
	ActiveTab = Tab;
	if (TabSwitcher)
	{
		TabSwitcher->SetActiveWidgetIndex(static_cast<int32>(Tab));
	}
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	Helper->ApplyInkButtonVisualState(TabDisplayBtn, GetTabControlState(EMurimSettingsTab::Display), false);
	Helper->ApplyInkButtonVisualState(TabCameraBtn, GetTabControlState(EMurimSettingsTab::Camera), false);
	Helper->ApplyInkButtonVisualState(TabControlsBtn, GetTabControlState(EMurimSettingsTab::ControlsReference), false);
}

void UMurimSettingsModalWidget::SetPendingWindowMode(EMurimWindowModeOption Mode)
{
	PendingWindowMode = Mode;
	if (WindowModeCombo)
	{
		bSuppressUiCallbacks = true;
		WindowModeCombo->SetSelectedOption(WindowModeToLabel(Mode));
		bSuppressUiCallbacks = false;
	}
	UpdateDisplayControlStates();
}

void UMurimSettingsModalWidget::SetPendingResolution(int32 Width, int32 Height)
{
	const FIntPoint Clamped = UMurimUserSettings::ClampWindowResolution(FIntPoint(Width, Height));
	PendingWidth = Clamped.X;
	PendingHeight = Clamped.Y;
	if (ResolutionCombo)
	{
		bSuppressUiCallbacks = true;
		const FString Label = FormatResolutionLabel(PendingWidth, PendingHeight);
		if (ResolutionCombo->FindOptionIndex(Label) == INDEX_NONE)
		{
			ResolutionCombo->AddOption(Label);
		}
		ResolutionCombo->SetSelectedOption(Label);
		bSuppressUiCallbacks = false;
	}
	UpdateDisplayControlStates();
}

void UMurimSettingsModalWidget::SetPendingVSync(bool bEnabled)
{
	bPendingVSync = bEnabled;
	if (VSyncCheckbox)
	{
		bSuppressUiCallbacks = true;
		VSyncCheckbox->SetIsChecked(bEnabled);
		bSuppressUiCallbacks = false;
	}
	if (VSyncStatusText)
	{
		VSyncStatusText->SetText(FText::FromString(bEnabled ? TEXT("ON") : TEXT("OFF")));
	}
	UpdateDisplayControlStates();
}

void UMurimSettingsModalWidget::ClickApplyDisplay()
{
	if (!IsApplyButtonEnabled())
	{
		return;
	}
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->ApplyDisplaySettings(PendingWindowMode, PendingWidth, PendingHeight, bPendingVSync, ConfigIniOverride);
		RefreshFromSettings();
	}
}

void UMurimSettingsModalWidget::ClickBack()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->CloseSettingsModal();
		}
	}
}

void UMurimSettingsModalWidget::SetScreenEdgePanning(bool bEnabled)
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->SetCameraSettingsImmediate(bEnabled, Settings->GetCameraSensitivity(), ConfigIniOverride);
	}
	if (EdgePanCheckbox)
	{
		bSuppressUiCallbacks = true;
		EdgePanCheckbox->SetIsChecked(bEnabled);
		bSuppressUiCallbacks = false;
	}
	if (EdgePanStatusText)
	{
		EdgePanStatusText->SetText(FText::FromString(bEnabled ? TEXT("ON") : TEXT("OFF")));
	}
}

void UMurimSettingsModalWidget::SetCameraSensitivity(float NewSensitivity)
{
	const float Clamped = FMath::Clamp(NewSensitivity, 0.25f, 2.50f);
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->SetCameraSettingsImmediate(Settings->IsScreenEdgePanningEnabled(), Clamped, ConfigIniOverride);
	}
	if (SensitivitySlider)
	{
		bSuppressUiCallbacks = true;
		SensitivitySlider->SetValue(Clamped);
		bSuppressUiCallbacks = false;
	}
	if (SensitivityValueText)
	{
		SensitivityValueText->SetText(FText::FromString(FString::Printf(TEXT("%.2f"), Clamped)));
	}
}

EMurimControlState UMurimSettingsModalWidget::GetApplyControlState() const
{
	return IsApplyButtonEnabled() ? EMurimControlState::Idle : EMurimControlState::Disabled;
}

EMurimControlState UMurimSettingsModalWidget::GetResolutionControlState() const
{
	return IsResolutionDropdownEnabled() ? EMurimControlState::Idle : EMurimControlState::Disabled;
}

EMurimControlState UMurimSettingsModalWidget::GetTabControlState(EMurimSettingsTab Tab) const
{
	return (ActiveTab == Tab) ? EMurimControlState::Selected : EMurimControlState::Idle;
}

bool UMurimSettingsModalWidget::IsApplyButtonEnabled() const
{
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return false;
	}
	return Settings->HasPendingDisplayChanges(PendingWindowMode, PendingWidth, PendingHeight, bPendingVSync);
}

bool UMurimSettingsModalWidget::IsResolutionDropdownEnabled() const
{
	return UMurimUserSettings::IsResolutionDropdownEnabled(PendingWindowMode);
}

FString UMurimSettingsModalWidget::GetSensitivityReadoutText() const
{
	return SensitivityValueText ? SensitivityValueText->GetText().ToString() : TEXT("1.00");
}

FString UMurimSettingsModalWidget::GetEdgePanStatusText() const
{
	return EdgePanStatusText ? EdgePanStatusText->GetText().ToString() : TEXT("ON");
}

FString UMurimSettingsModalWidget::GetVSyncStatusText() const
{
	return VSyncStatusText ? VSyncStatusText->GetText().ToString() : TEXT("ON");
}

void UMurimSettingsModalWidget::HandleTabDisplayClicked()
{
	SelectTab(EMurimSettingsTab::Display);
}

void UMurimSettingsModalWidget::HandleTabCameraClicked()
{
	SelectTab(EMurimSettingsTab::Camera);
}

void UMurimSettingsModalWidget::HandleTabControlsClicked()
{
	SelectTab(EMurimSettingsTab::ControlsReference);
}

void UMurimSettingsModalWidget::HandleWindowModeChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingWindowMode(LabelToWindowMode(SelectedItem));
	}
}

void UMurimSettingsModalWidget::HandleResolutionChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (bSuppressUiCallbacks)
	{
		return;
	}
	int32 W = 0;
	int32 H = 0;
	if (TryParseResolutionLabel(SelectedItem, W, H))
	{
		SetPendingResolution(W, H);
	}
}

void UMurimSettingsModalWidget::HandleVSyncChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingVSync(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleEdgePanChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetScreenEdgePanning(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleSensitivityChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetCameraSensitivity(NewValue);
	}
}

UWidget* UMurimSettingsModalWidget::HandleGenerateDropdownItem(FString Item)
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	UTextBlock* ItemText = NewObject<UTextBlock>(this);
	ItemText->SetText(FText::FromString(Item));
	ItemText->SetFont(Helper->BuildBodyFontInfo(Helper->GetTheme().BodySmallPt));
	ItemText->SetColorAndOpacity(FSlateColor(Helper->GetTheme().WarmIvoryText));
	return ItemText;
}

#if !UE_BUILD_SHIPPING
namespace
{
	void ApplyCheckboxPreviewState(
		UMurimUIStyleHelper* Helper,
		UCheckBox* Box,
		UTextBlock* Label,
		EMurimControlState State)
	{
		const bool bChecked = (State == EMurimControlState::Selected);
		const bool bEnabled = (State != EMurimControlState::Disabled);
		if (Box)
		{
			Box->SetWidgetStyle(Helper->BuildCheckboxStyleForState(State));
			Box->SetIsChecked(bChecked);
			Box->SetIsEnabled(bEnabled);
		}
		if (Label)
		{
			Label->SetText(FText::FromString(bChecked ? TEXT("ON") : TEXT("OFF")));
			Label->SetColorAndOpacity(FSlateColor(Helper->GetControlVisualSpec(State).TextColor));
		}
	}
}

void UMurimSettingsModalWidget::SetPlaytestControlPreviewState(EMurimControlType ControlType, EMurimControlState State)
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	if (!Helper)
	{
		return;
	}
	const bool bEnabled = (State != EMurimControlState::Disabled);
	switch (ControlType)
	{
		case EMurimControlType::ActionButton:
			Helper->ApplyInkButtonVisualState(BackBtn, State, false, true);
			Helper->ApplyInkButtonVisualState(ApplyBtn, State, false, true);
			break;
		case EMurimControlType::CheckboxToggle:
			ApplyCheckboxPreviewState(Helper, VSyncCheckbox, VSyncStatusText, State);
			ApplyCheckboxPreviewState(Helper, EdgePanCheckbox, EdgePanStatusText, State);
			break;
		case EMurimControlType::Dropdown:
			if (WindowModeCombo)
			{
				WindowModeCombo->SetWidgetStyle(Helper->BuildComboBoxStyleForState(State));
				WindowModeCombo->SetIsEnabled(bEnabled);
			}
			if (ResolutionCombo)
			{
				ResolutionCombo->SetWidgetStyle(Helper->BuildComboBoxStyleForState(State));
				ResolutionCombo->SetIsEnabled(bEnabled);
			}
			break;
		case EMurimControlType::Slider:
			if (SensitivitySlider)
			{
				SensitivitySlider->SetWidgetStyle(Helper->BuildSliderStyleForState(State));
				SensitivitySlider->SetIsEnabled(bEnabled);
			}
			if (SensitivityValueText)
			{
				SensitivityValueText->SetColorAndOpacity(FSlateColor(Helper->GetControlVisualSpec(State).TextColor));
			}
			break;
		default:
			break;
	}
}
#endif
