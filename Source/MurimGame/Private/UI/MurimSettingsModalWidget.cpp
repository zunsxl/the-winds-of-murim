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
	return LexTryParseString(OutW, *Left.TrimStartAndEnd()) && LexTryParseString(OutH, *Right.TrimStartAndEnd()) &&
	       OutW >= 1280 && OutH >= 720;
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

FString QualityPresetToLabel(EMurimGraphicsQualityPreset Preset)
{
	switch (Preset)
	{
	case EMurimGraphicsQualityPreset::Low:
		return TEXT("Low");
	case EMurimGraphicsQualityPreset::Medium:
		return TEXT("Medium");
	case EMurimGraphicsQualityPreset::Epic:
		return TEXT("Epic");
	case EMurimGraphicsQualityPreset::Cinematic:
		return TEXT("Cinematic");
	case EMurimGraphicsQualityPreset::High:
	default:
		return TEXT("High");
	}
}

EMurimGraphicsQualityPreset LabelToQualityPreset(const FString& Label)
{
	if (Label == TEXT("Low"))
	{
		return EMurimGraphicsQualityPreset::Low;
	}
	if (Label == TEXT("Medium"))
	{
		return EMurimGraphicsQualityPreset::Medium;
	}
	if (Label == TEXT("Epic"))
	{
		return EMurimGraphicsQualityPreset::Epic;
	}
	if (Label == TEXT("Cinematic"))
	{
		return EMurimGraphicsQualityPreset::Cinematic;
	}
	return EMurimGraphicsQualityPreset::High;
}

FString UpscalerToLabel(EMurimUpscalerMode Mode)
{
	switch (Mode)
	{
	case EMurimUpscalerMode::DLSS:
		return TEXT("DLSS");
	case EMurimUpscalerMode::DLAA:
		return TEXT("DLAA");
	case EMurimUpscalerMode::FSR:
		return TEXT("FSR");
	case EMurimUpscalerMode::XeSS:
		return TEXT("XeSS");
	case EMurimUpscalerMode::TSR:
	default:
		return TEXT("TSR");
	}
}

EMurimUpscalerMode LabelToUpscaler(const FString& Label)
{
	if (Label == TEXT("DLSS"))
	{
		return EMurimUpscalerMode::DLSS;
	}
	if (Label == TEXT("DLAA"))
	{
		return EMurimUpscalerMode::DLAA;
	}
	if (Label == TEXT("FSR"))
	{
		return EMurimUpscalerMode::FSR;
	}
	if (Label == TEXT("XeSS"))
	{
		return EMurimUpscalerMode::XeSS;
	}
	return EMurimUpscalerMode::TSR;
}

struct FToggleControlPair
{
	UCheckBox* CheckBox = nullptr;
	UTextBlock* StatusText = nullptr;
};

struct FSliderControlPair
{
	USlider* Slider = nullptr;
	UTextBlock* ValueText = nullptr;
};

struct FSliderBuildDesc
{
	FName RowName;
	FString Label;
	float MinVal = 0.0f;
	float MaxVal = 1.0f;
	float StepSize = 0.05f;
	FString DefaultText;
};

UHorizontalBox* MakeSettingRow(UWidgetTree* Tree, UVerticalBox* Parent, FName Name, const FString& Label,
                               UMurimUIStyleHelper* Helper)
{
	UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
	UTextBlock* LabelTxt = Helper->ConstructStyledText(Tree, FName(*(Name.ToString() + TEXT("_Label"))), Label,
	                                                   Helper->GetTheme().BodyHudPt);
	if (UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(LabelTxt))
	{
		LabelSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		LabelSlot->SetVerticalAlignment(VAlign_Center);
	}
	if (UVerticalBoxSlot* VSlot = Parent->AddChildToVerticalBox(Row))
	{
		VSlot->SetPadding(FMargin(0.0f, 6.0f));
		VSlot->SetHorizontalAlignment(HAlign_Fill);
	}
	return Row;
}

FToggleControlPair AddToggleSettingRow(UWidgetTree* Tree, UVerticalBox* Parent, UMurimUIStyleHelper* Helper,
                                       FName RowName, const FString& Label)
{
	UHorizontalBox* Row = MakeSettingRow(Tree, Parent, RowName, Label, Helper);
	const FString Prefix = RowName.ToString();
	FToggleControlPair Pair;
	Pair.CheckBox = Tree->ConstructWidget<UCheckBox>(UCheckBox::StaticClass(), FName(*(Prefix + TEXT("_Check"))));
	Pair.StatusText =
	    Helper->ConstructStyledText(Tree, FName(*(Prefix + TEXT("_Status"))), TEXT("ON"), Helper->GetTheme().BodyHudPt);
	Row->AddChildToHorizontalBox(Pair.CheckBox);
	if (UHorizontalBoxSlot* StatusSlot = Row->AddChildToHorizontalBox(Pair.StatusText))
	{
		StatusSlot->SetPadding(FMargin(8.0f, 0.0f, 0.0f, 0.0f));
		StatusSlot->SetVerticalAlignment(VAlign_Center);
	}
	return Pair;
}

FSliderControlPair AddSliderSettingRow(UWidgetTree* Tree, UVerticalBox* Parent, UMurimUIStyleHelper* Helper,
                                       const FSliderBuildDesc& Desc)
{
	UHorizontalBox* Row = MakeSettingRow(Tree, Parent, Desc.RowName, Desc.Label, Helper);
	const FString Prefix = Desc.RowName.ToString();
	USizeBox* Sizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(*(Prefix + TEXT("_Sizer"))));
	Sizer->SetWidthOverride(220.0f);
	FSliderControlPair Pair;
	Pair.Slider = Tree->ConstructWidget<USlider>(USlider::StaticClass(), FName(*(Prefix + TEXT("_Slider"))));
	Pair.Slider->SetMinValue(Desc.MinVal);
	Pair.Slider->SetMaxValue(Desc.MaxVal);
	Pair.Slider->SetStepSize(Desc.StepSize);
	Sizer->AddChild(Pair.Slider);
	if (UHorizontalBoxSlot* SSlot = Row->AddChildToHorizontalBox(Sizer))
	{
		SSlot->SetVerticalAlignment(VAlign_Center);
	}
	Pair.ValueText = Helper->ConstructStyledText(Tree, FName(*(Prefix + TEXT("_Value"))), Desc.DefaultText,
	                                             Helper->GetTheme().BodyHudPt);
	if (UHorizontalBoxSlot* ValSlot = Row->AddChildToHorizontalBox(Pair.ValueText))
	{
		ValSlot->SetPadding(FMargin(10.0f, 0.0f, 0.0f, 0.0f));
		ValSlot->SetVerticalAlignment(VAlign_Center);
	}
	return Pair;
}

bool UpdateCameraFlagInSettings(bool FMurimCameraUserSettings::* FieldPtr, bool bEnabled, const FString& IniOverride)
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		FMurimCameraUserSettings Next = Settings->GetCameraUserSettings();
		Next.*FieldPtr = bEnabled;
		Settings->SetCameraUserSettings(Next, IniOverride);
		return true;
	}
	return false;
}

// What the keys do for the hero on foot. The inspection camera keeps its own keys and is a development view.
const FMurimControlsRefRow HeroControlRows[] = {
    {TEXT("W / A / S / D"), TEXT("Move (View-Relative)"), TEXT("Live City")},
    {TEXT("Mouse Move"), TEXT("Look"), TEXT("Live City")},
    {TEXT("Shift"), TEXT("Sprint (Hold or Toggle)"), TEXT("Live City")},
    {TEXT("Alt"), TEXT("Walk On / Off"), TEXT("Live City")},
    {TEXT("Space"), TEXT("Jump"), TEXT("Live City")},
    {TEXT("E"), TEXT("Open / Close Door"), TEXT("Live City")},
    {TEXT("Q"), TEXT("Swap Camera Shoulder"), TEXT("Live City")},
    {TEXT("Home"), TEXT("Return to the Start"), TEXT("Live City")},
    {TEXT("T"), TEXT("Open / Close Pass Time Modal"), TEXT("Live City / Modal")},
    {TEXT("F10"), TEXT("Hide / Restore Exploration HUD"), TEXT("Live City")},
    {TEXT("Esc"), TEXT("System Menu / Close Modal"), TEXT("Global")},
    {TEXT("Settings \u2192 Graphics"), TEXT("5-Tier Scalability & Upscaler Controls"), TEXT("Menu")},
};

constexpr float RestDistanceM = 3.5f; // What a distance scale of 1 means to the player

UBorder* MakeKeycapBadge(UWidgetTree* Tree, UMurimUIStyleHelper* Helper, int32 Idx, const FString& Keycap,
                         int32 SmallPt)
{
	UBorder* KeyBadge =
	    Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(*FString::Printf(TEXT("CtrlBadge_%d"), Idx)));
	KeyBadge->SetPadding(FMargin(14.0f, 4.0f));
	const FMargin KeycapMargin = Helper->DidLoadFromDisk() ? Helper->GetTheme().KeycapBadgeMargin : FMargin(0.10f);
	FSlateBrush KeycapBrush =
	    Helper->MakeNineSliceBrush(Helper->GetTheme().KeycapBadgePath, KeycapMargin, Helper->GetTheme().PressedInk,
		                           Helper->GetTheme().BronzeGold, 1.0f);
	KeycapBrush.Margin = KeycapMargin;
	KeyBadge->SetBrush(KeycapBrush);
	UTextBlock* KeyText =
	    Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlKey_%d"), Idx)), Keycap, SmallPt);
	KeyText->SetJustification(ETextJustify::Center);
	if (UBorderSlot* BadgeSlot = Cast<UBorderSlot>(KeyBadge->SetContent(KeyText)))
	{
		BadgeSlot->SetHorizontalAlignment(HAlign_Center);
		BadgeSlot->SetVerticalAlignment(VAlign_Center);
	}
	return KeyBadge;
}

USizeBox* MakeControlsRefRow(UWidgetTree* Tree, UMurimUIStyleHelper* Helper, int32 Idx,
                             const FMurimControlsRefRow& Info, int32 SmallPt)
{
	USizeBox* RowSizer =
	    Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(*FString::Printf(TEXT("CtrlRowSizer_%d"), Idx)));
	RowSizer->SetHeightOverride(40.0f);
	UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(),
	                                                            FName(*FString::Printf(TEXT("CtrlRow_%d"), Idx)));
	if (USizeBoxSlot* RowBoxSlot = Cast<USizeBoxSlot>(RowSizer->AddChild(Row)))
	{
		RowBoxSlot->SetHorizontalAlignment(HAlign_Fill);
		RowBoxSlot->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* BadgeSizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(),
	                                                       FName(*FString::Printf(TEXT("CtrlBadgeSizer_%d"), Idx)));
	BadgeSizer->SetWidthOverride(228.0f);
	BadgeSizer->SetMinDesiredWidth(228.0f);
	BadgeSizer->SetHeightOverride(32.0f);
	if (USizeBoxSlot* BadgeBoxSlot =
	        Cast<USizeBoxSlot>(BadgeSizer->AddChild(MakeKeycapBadge(Tree, Helper, Idx, Info.Keycap, SmallPt))))
	{
		BadgeBoxSlot->SetHorizontalAlignment(HAlign_Fill);
		BadgeBoxSlot->SetVerticalAlignment(VAlign_Fill);
	}
	if (UHorizontalBoxSlot* KeySlot = Row->AddChildToHorizontalBox(BadgeSizer))
	{
		KeySlot->SetPadding(FMargin(0.0f, 2.0f, 14.0f, 2.0f));
		KeySlot->SetVerticalAlignment(VAlign_Center);
	}

	UTextBlock* ActText =
	    Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlAct_%d"), Idx)), Info.ActionLabel, SmallPt);
	if (UHorizontalBoxSlot* ActSlot = Row->AddChildToHorizontalBox(ActText))
	{
		ActSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		ActSlot->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* CtxText =
	    Helper->ConstructStyledText(Tree, FName(*FString::Printf(TEXT("CtrlCtx_%d"), Idx)), Info.ContextLabel, SmallPt);
	CtxText->SetColorAndOpacity(FSlateColor(Helper->GetTheme().BronzeGold));
	if (UHorizontalBoxSlot* CtxSlot = Row->AddChildToHorizontalBox(CtxText))
	{
		CtxSlot->SetPadding(FMargin(8.0f, 0.0f, 12.0f, 0.0f));
		CtxSlot->SetVerticalAlignment(VAlign_Center);
	}
	return RowSizer;
}
} // namespace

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
	Sizer->SetWidthOverride(820.0f);
	Sizer->SetMaxDesiredHeight(636.0f);
	if (UOverlaySlot* ModalSlot = RootOverlay->AddChildToOverlay(Sizer))
	{
		ModalSlot->SetHorizontalAlignment(HAlign_Center);
		ModalSlot->SetVerticalAlignment(VAlign_Center);
	}

	ModalFrameBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SettingsModalFrame"));
	ModalFrameBorder->SetPadding(FMargin(36.0f, 26.0f, 36.0f, 28.0f));
	Sizer->AddChild(ModalFrameBorder);

	UVerticalBox* RootStack =
	    WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SettingsStack"));
	ModalFrameBorder->SetContent(RootStack);

	HeaderText = Helper->ConstructStyledText(WidgetTree, TEXT("SettingsHeader"), TEXT("SETTINGS & CONTROLS"),
	                                         Helper->GetTheme().DisplayModalHeaderPt, true);
	UImage* DividerPtr = nullptr;
	DividerSizer = Helper->ConstructDividerLine(WidgetTree, TEXT("SettingsDivider"), 720.0f, &DividerPtr);
	DividerImage = DividerPtr;
	BuildTabsRow(RootStack, Helper, BodyPt);
	TabSwitcher =
	    WidgetTree->ConstructWidget<UWidgetSwitcher>(UWidgetSwitcher::StaticClass(), TEXT("SettingsTabSwitcher"));
	if (UVerticalBoxSlot* SwitchSlot = RootStack->AddChildToVerticalBox(TabSwitcher))
	{
		SwitchSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		SwitchSlot->SetPadding(FMargin(0.0f, 6.0f));
	}
	BuildDisplayTab(TabSwitcher, Helper, BodyPt);
	BuildGraphicsTab(TabSwitcher, Helper, BodyPt);
	BuildCameraTab(TabSwitcher, Helper, BodyPt);
	BuildControlsTab(TabSwitcher, Helper, Helper->GetTheme().BodySmallPt);
	BuildModalFooter(RootStack, Helper, BodyPt);
}

void UMurimSettingsModalWidget::BuildModalFooter(UVerticalBox* RootStack, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	UHorizontalBox* FooterRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsFooterRow"));
	ApplyBtn = Helper->ConstructInkButton(WidgetTree, TEXT("DisplayApplyBtn"), TEXT("Apply"), BodyPt);
	BackBtn = Helper->ConstructInkButton(WidgetTree, TEXT("SettingsBackBtn"), TEXT("Back"), BodyPt);
	if (UHorizontalBoxSlot* ApplySlot = FooterRow->AddChildToHorizontalBox(ApplyBtn.OuterFrame))
	{
		ApplySlot->SetPadding(FMargin(0.0f, 0.0f, 12.0f, 0.0f));
	}
	FooterRow->AddChildToHorizontalBox(BackBtn.OuterFrame);
	if (UVerticalBoxSlot* FootSlot = RootStack->AddChildToVerticalBox(FooterRow))
	{
		FootSlot->SetHorizontalAlignment(HAlign_Right);
		FootSlot->SetPadding(FMargin(0.0f, 10.0f, 4.0f, 2.0f));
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
		DivSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 10.0f));
	}
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	UHorizontalBox* TabsRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsTabsRow"));
	TabDisplayBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabDisplayBtn"), TEXT("Display"), BodyPt);
	TabGraphicsBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabGraphicsBtn"), Theme.GraphicsTabLabel, BodyPt);
	TabCameraBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabCameraBtn"), Theme.CameraTabLabel, BodyPt);
	TabControlsBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TabControlsBtn"), TEXT("Controls Reference"), BodyPt);

	const FMurimInkButtonRefs* Tabs[] = {&TabDisplayBtn, &TabGraphicsBtn, &TabCameraBtn, &TabControlsBtn};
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
	WindowModeCombo =
	    WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("WindowModeCombo"));
	WindowModeCombo->AddOption(TEXT("Fullscreen"));
	WindowModeCombo->AddOption(TEXT("Borderless Windowed"));
	WindowModeCombo->AddOption(TEXT("Windowed"));
	ModeRow->AddChildToHorizontalBox(WindowModeCombo);

	UHorizontalBox* ResRow = MakeSettingRow(WidgetTree, Box, TEXT("ResolutionRow"), TEXT("Resolution"), Helper);
	UBorder* ResolutionStateBacking =
	    WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ResolutionStateBacking"));
	ResolutionStateBacking->SetPadding(FMargin(6.0f, 2.0f));
	ResolutionStateLabel =
	    Helper->ConstructStyledText(WidgetTree, TEXT("ResolutionStateLabel"), TEXT(""), Helper->GetTheme().BodySmallPt);
	ResolutionStateBacking->SetContent(ResolutionStateLabel);
	ResolutionStateBacking->SetVisibility(ESlateVisibility::Collapsed);
	if (UHorizontalBoxSlot* StateSlot = ResRow->AddChildToHorizontalBox(ResolutionStateBacking))
	{
		StateSlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
		StateSlot->SetVerticalAlignment(VAlign_Center);
	}
	ResolutionCombo =
	    WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("ResolutionCombo"));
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
}

void UMurimSettingsModalWidget::BuildGraphicsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("GraphicsTabBox"));
	Switcher->AddChild(Box);
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();

	UHorizontalBox* PresetRow =
	    MakeSettingRow(WidgetTree, Box, TEXT("QualityPresetRow"), Theme.QualityPresetLabel, Helper);
	QualityPresetCombo =
	    WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("QualityPresetCombo"));
	QualityPresetCombo->AddOption(TEXT("Low"));
	QualityPresetCombo->AddOption(TEXT("Medium"));
	QualityPresetCombo->AddOption(TEXT("High"));
	QualityPresetCombo->AddOption(TEXT("Epic"));
	QualityPresetCombo->AddOption(TEXT("Cinematic"));
	PresetRow->AddChildToHorizontalBox(QualityPresetCombo);

	UHorizontalBox* UpscalerRow =
	    MakeSettingRow(WidgetTree, Box, TEXT("UpscalerModeRow"), Theme.UpscalerModeLabel, Helper);
	UpscalerModeCombo =
	    WidgetTree->ConstructWidget<UComboBoxString>(UComboBoxString::StaticClass(), TEXT("UpscalerModeCombo"));
	UpscalerRow->AddChildToHorizontalBox(UpscalerModeCombo);
	PopulateUpscalerOptions();

	const FSliderControlPair ScalePair = AddSliderSettingRow(
	    WidgetTree, Box, Helper,
	    FSliderBuildDesc{TEXT("RenderScaleRow"), Theme.RenderScaleLabel, 50.0f, 100.0f, 5.0f, TEXT("100%")});
	RenderScaleSlider = ScalePair.Slider;
	RenderScaleValueText = ScalePair.ValueText;

	const FSliderControlPair SharpPair = AddSliderSettingRow(
	    WidgetTree, Box, Helper,
	    FSliderBuildDesc{TEXT("SharpnessRow"), Theme.SharpnessLabel, 0.00f, 1.00f, 0.05f, TEXT("0.35")});
	UpscalerSharpnessSlider = SharpPair.Slider;
	UpscalerSharpnessValueText = SharpPair.ValueText;
}

void UMurimSettingsModalWidget::BuildCameraTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 BodyPt)
{
	USizeBox* ScrollSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CameraScrollSizer"));
	ScrollSizer->SetHeightOverride(40.0f * 9.0f);
	Switcher->AddChild(ScrollSizer);

	CameraScrollBox = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("CameraScrollBox"));
	ScrollSizer->AddChild(CameraScrollBox);

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("CameraTabBox"));
	if (UScrollBoxSlot* ScrollSlot = Cast<UScrollBoxSlot>(CameraScrollBox->AddChild(Box)))
	{
		ScrollSlot->SetHorizontalAlignment(HAlign_Fill);
	}
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();

	const FSliderControlPair SensPair = AddSliderSettingRow(
	    WidgetTree, Box, Helper,
	    FSliderBuildDesc{TEXT("SensitivityRow"), Theme.MouseSensitivityLabel, 0.25f, 2.50f, 0.05f, TEXT("1.00")});
	SensitivitySlider = SensPair.Slider;
	SensitivityValueText = SensPair.ValueText;

	const FToggleControlPair InvertYPair =
	    AddToggleSettingRow(WidgetTree, Box, Helper, TEXT("InvertLookYRow"), Theme.InvertLookYLabel);
	InvertLookYCheckbox = InvertYPair.CheckBox;
	InvertLookYStatusText = InvertYPair.StatusText;

	const FSliderControlPair SpeedPair =
	    AddSliderSettingRow(WidgetTree, Box, Helper,
		                    FSliderBuildDesc{TEXT("BaseFlightSpeedRow"), Theme.BaseFlightSpeedLabel, 300.0f, 1800.0f,
		                                     50.0f, TEXT("600 cm/s")});
	BaseFlightSpeedSlider = SpeedPair.Slider;
	BaseFlightSpeedValueText = SpeedPair.ValueText;
	BuildHeroRows(Box, Helper);
}

void UMurimSettingsModalWidget::BuildHeroRows(UVerticalBox* Box, UMurimUIStyleHelper* Helper)
{
	const FSliderControlPair FovPair = AddSliderSettingRow(
	    WidgetTree, Box, Helper,
	    FSliderBuildDesc{TEXT("HeroFovRow"), TEXT("Field of View"), MurimHeroSettingLimits::MinFovDeg,
	                     MurimHeroSettingLimits::MaxFovDeg, 1.0f, TEXT("75\u00B0")});
	HeroFovSlider = FovPair.Slider;
	HeroFovValueText = FovPair.ValueText;

	const FSliderControlPair DistancePair = AddSliderSettingRow(
	    WidgetTree, Box, Helper,
	    FSliderBuildDesc{TEXT("HeroDistanceRow"), TEXT("Camera Distance"), MurimHeroSettingLimits::MinDistanceScale,
	                     MurimHeroSettingLimits::MaxDistanceScale, 0.05f, TEXT("3.50 m")});
	HeroDistanceSlider = DistancePair.Slider;
	HeroDistanceValueText = DistancePair.ValueText;

	const FToggleControlPair RecenterPair =
	    AddToggleSettingRow(WidgetTree, Box, Helper, TEXT("HeroRecenterRow"), TEXT("Recentre Behind Hero"));
	HeroRecenterCheckbox = RecenterPair.CheckBox;
	HeroRecenterStatusText = RecenterPair.StatusText;

	const FToggleControlPair LeftShoulderPair =
	    AddToggleSettingRow(WidgetTree, Box, Helper, TEXT("HeroLeftShoulderRow"), TEXT("Camera Over Left Shoulder"));
	HeroLeftShoulderCheckbox = LeftShoulderPair.CheckBox;
	HeroLeftShoulderStatusText = LeftShoulderPair.StatusText;

	const FToggleControlPair MotionBlurPair =
	    AddToggleSettingRow(WidgetTree, Box, Helper, TEXT("HeroMotionBlurRow"), TEXT("Motion Blur"));
	HeroMotionBlurCheckbox = MotionBlurPair.CheckBox;
	HeroMotionBlurStatusText = MotionBlurPair.StatusText;

	const FToggleControlPair SprintTogglePair =
	    AddToggleSettingRow(WidgetTree, Box, Helper, TEXT("HeroSprintToggleRow"), TEXT("Sprint Toggle"));
	HeroSprintToggleCheckbox = SprintTogglePair.CheckBox;
	HeroSprintToggleStatusText = SprintTogglePair.StatusText;
}

void UMurimSettingsModalWidget::BuildControlsTab(UWidgetSwitcher* Switcher, UMurimUIStyleHelper* Helper, int32 SmallPt)
{
	// Size ScrollBox viewport to exact integer row stride (9 x 40 px = 360 px) so no bottom row slices mid-line.
	USizeBox* ScrollSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("ControlsScrollSizer"));
	ScrollSizer->SetHeightOverride(40.0f * 9.0f);
	Switcher->AddChild(ScrollSizer);

	ControlsScrollBox = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("ControlsScrollBox"));
	ScrollSizer->AddChild(ControlsScrollBox);

	ControlsRowCount = UE_ARRAY_COUNT(HeroControlRows);
	for (int32 Idx = 0; Idx < ControlsRowCount; ++Idx)
	{
		USizeBox* RowSizer = MakeControlsRefRow(WidgetTree, Helper, Idx, HeroControlRows[Idx], SmallPt);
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
	SupportedResolutions = UMurimUserSettings::BuildSupportedDesktopResolutions();
	if (SupportedResolutions.Num() == 0)
	{
		SupportedResolutions.Add(FIntPoint(1280, 720));
		SupportedResolutions.Add(FIntPoint(1920, 1080));
		SupportedResolutions.Add(FIntPoint(1920, 1200));
		SupportedResolutions.Add(FIntPoint(3440, 1440));
	}
	for (const FIntPoint& Res : SupportedResolutions)
	{
		ResolutionCombo->AddOption(FormatResolutionLabel(Res.X, Res.Y));
	}
}

void UMurimSettingsModalWidget::PopulateUpscalerOptions()
{
	if (!UpscalerModeCombo)
	{
		return;
	}
	UpscalerModeCombo->ClearOptions();
	AvailableUpscalers = UMurimUserSettings::QueryAvailableUpscalerModes();
	for (const EMurimUpscalerMode Mode : AvailableUpscalers)
	{
		UpscalerModeCombo->AddOption(UpscalerToLabel(Mode));
	}
}

void UMurimSettingsModalWidget::ConfigureComboBoxStyle(UComboBoxString* Combo, UMurimUIStyleHelper* Helper,
                                                       const FComboBoxStyle& ComboStyle, const FTableRowStyle& RowStyle)
{
	if (!Combo || !Helper)
	{
		return;
	}
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	PRAGMA_DISABLE_DEPRECATION_WARNINGS
	Combo->Font = Helper->BuildBodyFontInfo(Theme.BodySmallPt);
	Combo->ForegroundColor = FSlateColor(Theme.WarmIvoryText);
	PRAGMA_ENABLE_DEPRECATION_WARNINGS
	if (!Combo->OnGenerateWidgetEvent.IsBound())
	{
		Combo->OnGenerateWidgetEvent.BindDynamic(this, &UMurimSettingsModalWidget::HandleGenerateDropdownItem);
	}
	Combo->SetWidgetStyle(ComboStyle);
	Combo->SetItemStyle(RowStyle);
}

void UMurimSettingsModalWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (DimBackdrop)
	{
		FSlateBrush DimBrush;
		DimBrush.DrawAs = ESlateBrushDrawType::Box;
		DimBrush.TintColor =
		    FSlateColor(FLinearColor(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 0.50f));
		DimBackdrop->SetBrush(DimBrush);
	}
	if (ModalFrameBorder)
	{
		ModalFrameBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.ModalFramePath, Theme.ModalFrameMargin,
		                                                      Theme.PanelSlate, Theme.BronzeGold, 2.0f));
	}
	if (HeaderText)
	{
		HeaderText->SetFont(Helper->BuildDisplayFontInfo(Theme.DisplayModalHeaderPt));
		HeaderText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	}
	if (DividerImage)
	{
		DividerImage->SetBrush(
		    Helper->MakeImageBrush(Theme.DividerLinePath, FVector2D(720.0, 18.0), FLinearColor::White));
	}
	UComboBoxString* Combos[] = {WindowModeCombo, ResolutionCombo, QualityPresetCombo, UpscalerModeCombo};
	const FComboBoxStyle ComboStyle = Helper->BuildComboBoxStyle();
	const FTableRowStyle RowStyle = Helper->BuildDropdownRowStyle();
	for (UComboBoxString* Combo : Combos)
	{
		ConfigureComboBoxStyle(Combo, Helper, ComboStyle, RowStyle);
	}
	const FCheckBoxStyle CheckStyle = Helper->BuildCheckboxStyle();
	for (UCheckBox* Box : GetCheckBoxes())
	{
		if (Box)
		{
			Box->SetWidgetStyle(CheckStyle);
		}
	}
	const FSliderStyle SliderStyle = Helper->BuildSliderStyle();
	for (USlider* Slider : GetSliders())
	{
		if (Slider)
		{
			Slider->SetWidgetStyle(SliderStyle);
		}
	}
	Helper->ApplyInkButtonVisualState(BackBtn, EMurimControlState::Idle, false);
	SelectTab(ActiveTab);
	RefreshFromSettings();
}

void UMurimSettingsModalWidget::BindTabAndFooterDelegates()
{
	if (TabDisplayBtn.Button)
	{
		TabDisplayBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleTabDisplayClicked);
	}
	if (TabGraphicsBtn.Button)
	{
		TabGraphicsBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleTabGraphicsClicked);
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
}

void UMurimSettingsModalWidget::BindDisplayAndGraphicsDelegates()
{
	if (WindowModeCombo)
	{
		WindowModeCombo->OnSelectionChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleWindowModeChanged);
	}
	if (ResolutionCombo)
	{
		ResolutionCombo->OnSelectionChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleResolutionChanged);
	}
	if (QualityPresetCombo)
	{
		QualityPresetCombo->OnSelectionChanged.AddUniqueDynamic(this,
		                                                        &UMurimSettingsModalWidget::HandleQualityPresetChanged);
	}
	if (UpscalerModeCombo)
	{
		UpscalerModeCombo->OnSelectionChanged.AddUniqueDynamic(this,
		                                                       &UMurimSettingsModalWidget::HandleUpscalerModeChanged);
	}
	UComboBoxString* Combos[] = {WindowModeCombo, ResolutionCombo, QualityPresetCombo, UpscalerModeCombo};
	for (UComboBoxString* Combo : Combos)
	{
		if (Combo && !Combo->OnGenerateWidgetEvent.IsBound())
		{
			Combo->OnGenerateWidgetEvent.BindDynamic(this, &UMurimSettingsModalWidget::HandleGenerateDropdownItem);
		}
	}
	if (VSyncCheckbox)
	{
		VSyncCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleVSyncChanged);
	}
	if (RenderScaleSlider)
	{
		RenderScaleSlider->OnValueChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleRenderScaleChanged);
	}
	if (UpscalerSharpnessSlider)
	{
		UpscalerSharpnessSlider->OnValueChanged.AddUniqueDynamic(
		    this, &UMurimSettingsModalWidget::HandleUpscalerSharpnessChanged);
	}
}

void UMurimSettingsModalWidget::BindCameraDelegates()
{
	if (InvertLookYCheckbox)
	{
		InvertLookYCheckbox->OnCheckStateChanged.AddUniqueDynamic(this,
		                                                          &UMurimSettingsModalWidget::HandleInvertLookYChanged);
	}
	if (SensitivitySlider)
	{
		SensitivitySlider->OnValueChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleSensitivityChanged);
	}
	if (BaseFlightSpeedSlider)
	{
		BaseFlightSpeedSlider->OnValueChanged.AddUniqueDynamic(
		    this, &UMurimSettingsModalWidget::HandleBaseFlightSpeedChanged);
	}
	BindHeroDelegates();
}

void UMurimSettingsModalWidget::BindHeroDelegates()
{
	if (HeroFovSlider)
	{
		HeroFovSlider->OnValueChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleHeroFovChanged);
	}
	if (HeroDistanceSlider)
	{
		HeroDistanceSlider->OnValueChanged.AddUniqueDynamic(this,
		                                                    &UMurimSettingsModalWidget::HandleHeroDistanceChanged);
	}
	if (HeroRecenterCheckbox)
	{
		HeroRecenterCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleHeroRecenterChanged);
	}
	if (HeroLeftShoulderCheckbox)
	{
		HeroLeftShoulderCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleHeroLeftShoulderChanged);
	}
	if (HeroMotionBlurCheckbox)
	{
		HeroMotionBlurCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleHeroMotionBlurChanged);
	}
	if (HeroSprintToggleCheckbox)
	{
		HeroSprintToggleCheckbox->OnCheckStateChanged.AddUniqueDynamic(this, &UMurimSettingsModalWidget::HandleHeroSprintToggleChanged);
	}
}

TArray<USlider*> UMurimSettingsModalWidget::GetSliders() const
{
	return {RenderScaleSlider,     UpscalerSharpnessSlider, SensitivitySlider,
	        BaseFlightSpeedSlider, HeroFovSlider,           HeroDistanceSlider};
}

TArray<UCheckBox*> UMurimSettingsModalWidget::GetCheckBoxes() const
{
	return {VSyncCheckbox,            InvertLookYCheckbox,    HeroRecenterCheckbox,
	        HeroLeftShoulderCheckbox, HeroMotionBlurCheckbox, HeroSprintToggleCheckbox};
}

void UMurimSettingsModalWidget::NativeConstruct()
{
	Super::NativeConstruct();
	BindTabAndFooterDelegates();
	BindDisplayAndGraphicsDelegates();
	BindCameraDelegates();
	RefreshFromSettings();
}

void UMurimSettingsModalWidget::NativeDestruct()
{
	UButton* Buttons[] = {TabDisplayBtn.Button,  TabGraphicsBtn.Button, TabCameraBtn.Button,
	                      TabControlsBtn.Button, ApplyBtn.Button,       BackBtn.Button};
	for (UButton* Btn : Buttons)
	{
		if (Btn)
		{
			Btn->OnClicked.RemoveAll(this);
		}
	}
	UComboBoxString* Combos[] = {WindowModeCombo, ResolutionCombo, QualityPresetCombo, UpscalerModeCombo};
	for (UComboBoxString* Combo : Combos)
	{
		if (Combo)
		{
			Combo->OnSelectionChanged.RemoveAll(this);
			Combo->OnGenerateWidgetEvent.Unbind();
		}
	}
	for (UCheckBox* Box : GetCheckBoxes())
	{
		if (Box)
		{
			Box->OnCheckStateChanged.RemoveAll(this);
		}
	}
	for (USlider* Slider : GetSliders())
	{
		if (Slider)
		{
			Slider->OnValueChanged.RemoveAll(this);
		}
	}
	Super::NativeDestruct();
}

void UMurimSettingsModalWidget::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	if (bReleaseChildren)
	{
		for (TObjectPtr<UTextBlock>& Item : GeneratedDropdownItems)
		{
			if (Item)
			{
				Item->ReleaseSlateResources(true);
			}
		}
		GeneratedDropdownItems.Reset();
	}
}

void UMurimSettingsModalWidget::RefreshDisplayAndGraphicsRows()
{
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
	if (QualityPresetCombo)
	{
		QualityPresetCombo->SetSelectedOption(QualityPresetToLabel(PendingQualityPreset));
	}
	if (UpscalerModeCombo)
	{
		const FString UpLabel = UpscalerToLabel(PendingUpscalerMode);
		if (UpscalerModeCombo->FindOptionIndex(UpLabel) == INDEX_NONE)
		{
			UpscalerModeCombo->AddOption(UpLabel);
		}
		UpscalerModeCombo->SetSelectedOption(UpLabel);
	}
	SyncCameraToggleUi(VSyncCheckbox, VSyncStatusText, bPendingVSync);
}

void UMurimSettingsModalWidget::RefreshCameraRows(const FMurimCameraUserSettings& Cam)
{
	if (SensitivitySlider)
	{
		SensitivitySlider->SetValue(Cam.MouseLookSensitivity);
	}
	if (SensitivityValueText)
	{
		SensitivityValueText->SetText(FText::FromString(FString::Printf(TEXT("%.2f"), Cam.MouseLookSensitivity)));
	}
	SyncCameraToggleUi(InvertLookYCheckbox, InvertLookYStatusText, Cam.bInvertLookY);
	if (BaseFlightSpeedSlider)
	{
		BaseFlightSpeedSlider->SetValue(Cam.BaseFlightSpeedCmPerSec);
	}
	if (BaseFlightSpeedValueText)
	{
		BaseFlightSpeedValueText->SetText(
		    FText::FromString(FString::Printf(TEXT("%d cm/s"), FMath::RoundToInt(Cam.BaseFlightSpeedCmPerSec))));
	}
}

void UMurimSettingsModalWidget::RefreshFromSettings()
{
	UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	bSuppressUiCallbacks = true;
	const FMurimDisplayGraphicsSettings DG = Settings->GetDisplayGraphicsSettings();
	PendingWindowMode = DG.WindowMode;
	PendingWidth = DG.Width;
	PendingHeight = DG.Height;
	bPendingVSync = DG.bVSyncEnabled;
	PendingQualityPreset = DG.GraphicsQualityPreset;
	PendingUpscalerMode = DG.UpscalerMode;
	PendingRenderScalePct = DG.RenderScalePct;
	PendingUpscalerSharpness = DG.UpscalerSharpness;

	RefreshDisplayAndGraphicsRows();
	RefreshCameraRows(Settings->GetCameraUserSettings());

	bSuppressUiCallbacks = false;
	RefreshHeroRows();
	UpdateDisplayControlStates();
	UpdateGraphicsControlStates();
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
		if (UBorder* StateBacking = Cast<UBorder>(ResolutionStateLabel->GetParent()))
		{
			if (bResEnabled)
			{
				StateBacking->SetVisibility(ESlateVisibility::Collapsed);
				StateBacking->SetBrush(FSlateNoResource());
			}
			else
			{
				FSlateBrush PillBrush;
				PillBrush.DrawAs = ESlateBrushDrawType::RoundedBox;
				PillBrush.TintColor = FSlateColor(FLinearColor::FromSRGBColor(FColor(0x26, 0x23, 0x20, 255)));
				PillBrush.OutlineSettings = FSlateBrushOutlineSettings(2.0f, ResSpec.BorderColor, 1.0f);
				StateBacking->SetBrush(PillBrush);
				StateBacking->SetPadding(FMargin(6.0f, 2.0f));
				StateBacking->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
			}
		}
	}

	const EMurimControlState ApplyState = GetApplyControlState();
	Helper->ApplyInkButtonVisualState(ApplyBtn, ApplyState, false);
}

void UMurimSettingsModalWidget::UpdateGraphicsControlStates()
{
	const bool bScaleEnabled = IsRenderScaleSliderEnabled();
	const float DisplayScale = bScaleEnabled ? PendingRenderScalePct : 100.0f;
	if (RenderScaleSlider)
	{
		bSuppressUiCallbacks = true;
		RenderScaleSlider->SetValue(DisplayScale);
		bSuppressUiCallbacks = false;
		RenderScaleSlider->SetIsEnabled(bScaleEnabled);
	}
	if (RenderScaleValueText)
	{
		const FString ScaleStr =
		    bScaleEnabled ? FString::Printf(TEXT("%d%%"), FMath::RoundToInt(DisplayScale)) : TEXT("100% [DLAA]");
		RenderScaleValueText->SetText(FText::FromString(ScaleStr));
	}
	if (UpscalerSharpnessSlider)
	{
		bSuppressUiCallbacks = true;
		UpscalerSharpnessSlider->SetValue(PendingUpscalerSharpness);
		bSuppressUiCallbacks = false;
	}
	if (UpscalerSharpnessValueText)
	{
		UpscalerSharpnessValueText->SetText(FText::FromString(FString::Printf(TEXT("%.2f"), PendingUpscalerSharpness)));
	}
	UpdateDisplayControlStates();
}

FMurimDisplayGraphicsSettings UMurimSettingsModalWidget::BuildPendingDisplayGraphics() const
{
	FMurimDisplayGraphicsSettings Out;
	Out.WindowMode = PendingWindowMode;
	Out.Width = PendingWidth;
	Out.Height = PendingHeight;
	Out.bVSyncEnabled = bPendingVSync;
	Out.GraphicsQualityPreset = PendingQualityPreset;
	Out.UpscalerMode = PendingUpscalerMode;
	Out.RenderScalePct = (PendingUpscalerMode == EMurimUpscalerMode::DLAA) ? 100.0f : PendingRenderScalePct;
	Out.UpscalerSharpness = PendingUpscalerSharpness;
	return Out;
}

void UMurimSettingsModalWidget::SyncCameraToggleUi(UCheckBox* Box, UTextBlock* Label, bool bEnabled)
{
	if (Box)
	{
		const bool bPrevSuppress = bSuppressUiCallbacks;
		bSuppressUiCallbacks = true;
		Box->SetIsChecked(bEnabled);
		bSuppressUiCallbacks = bPrevSuppress;
	}
	if (Label)
	{
		Label->SetText(FText::FromString(bEnabled ? TEXT("ON") : TEXT("OFF")));
	}
}

void UMurimSettingsModalWidget::SelectTab(EMurimSettingsTab Tab)
{
	ActiveTab = Tab;
	if (TabSwitcher)
	{
		TabSwitcher->SetActiveWidgetIndex(static_cast<int32>(Tab));
	}
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	struct FTabPair
	{
		EMurimSettingsTab TabId;
		const FMurimInkButtonRefs* Btn;
	};
	const FTabPair Pairs[] = {
	    {EMurimSettingsTab::Display, &TabDisplayBtn},
	    {EMurimSettingsTab::Graphics, &TabGraphicsBtn},
	    {EMurimSettingsTab::Camera, &TabCameraBtn},
	    {EMurimSettingsTab::ControlsReference, &TabControlsBtn},
	};
	for (const FTabPair& Pair : Pairs)
	{
		Helper->ApplyInkButtonVisualState(*Pair.Btn, GetTabControlState(Pair.TabId), false);
	}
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
	SyncCameraToggleUi(VSyncCheckbox, VSyncStatusText, bEnabled);
	UpdateDisplayControlStates();
}

void UMurimSettingsModalWidget::SetPendingGraphicsPreset(EMurimGraphicsQualityPreset Preset)
{
	PendingQualityPreset = Preset;
	if (QualityPresetCombo)
	{
		bSuppressUiCallbacks = true;
		QualityPresetCombo->SetSelectedOption(QualityPresetToLabel(PendingQualityPreset));
		bSuppressUiCallbacks = false;
	}
	UpdateGraphicsControlStates();
}

void UMurimSettingsModalWidget::SetPendingUpscalerMode(EMurimUpscalerMode Mode)
{
	PendingUpscalerMode = UMurimUserSettings::IsUpscalerModeSupported(Mode) ? Mode : EMurimUpscalerMode::TSR;
	if (PendingUpscalerMode == EMurimUpscalerMode::DLAA)
	{
		PendingRenderScalePct = 100.0f;
	}
	if (UpscalerModeCombo)
	{
		bSuppressUiCallbacks = true;
		UpscalerModeCombo->SetSelectedOption(UpscalerToLabel(PendingUpscalerMode));
		bSuppressUiCallbacks = false;
	}
	UpdateGraphicsControlStates();
}

void UMurimSettingsModalWidget::SetPendingRenderScalePct(float Pct)
{
	PendingRenderScalePct =
	    (PendingUpscalerMode == EMurimUpscalerMode::DLAA) ? 100.0f : FMath::Clamp(Pct, 50.0f, 100.0f);
	UpdateGraphicsControlStates();
}

void UMurimSettingsModalWidget::SetPendingUpscalerSharpness(float Sharpness)
{
	PendingUpscalerSharpness = FMath::Clamp(Sharpness, 0.0f, 1.0f);
	UpdateGraphicsControlStates();
}

void UMurimSettingsModalWidget::ClickApplyDisplay()
{
	if (!IsApplyButtonEnabled())
	{
		return;
	}
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		Settings->ApplyDisplayAndGraphicsSettings(BuildPendingDisplayGraphics(), ConfigIniOverride);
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

void UMurimSettingsModalWidget::SetInvertLookY(bool bEnabled)
{
	UpdateCameraFlagInSettings(&FMurimCameraUserSettings::bInvertLookY, bEnabled, ConfigIniOverride);
	SyncCameraToggleUi(InvertLookYCheckbox, InvertLookYStatusText, bEnabled);
}

void UMurimSettingsModalWidget::ApplyCameraSliderSetting(float FMurimCameraUserSettings::* FieldPtr, float NewValue,
                                                         const FVector2D& Range, USlider* Slider, UTextBlock* ValueText)
{
	const float Clamped = FMath::Clamp(NewValue, static_cast<float>(Range.X), static_cast<float>(Range.Y));
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		FMurimCameraUserSettings Next = Settings->GetCameraUserSettings();
		Next.*FieldPtr = Clamped;
		Settings->SetCameraUserSettings(Next, ConfigIniOverride);
	}
	if (Slider)
	{
		bSuppressUiCallbacks = true;
		Slider->SetValue(Clamped);
		bSuppressUiCallbacks = false;
	}
	if (ValueText)
	{
		if (FieldPtr == &FMurimCameraUserSettings::BaseFlightSpeedCmPerSec)
		{
			ValueText->SetText(FText::FromString(FString::Printf(TEXT("%d cm/s"), FMath::RoundToInt(Clamped))));
		}
		else
		{
			ValueText->SetText(FText::FromString(FString::Printf(TEXT("%.2f"), Clamped)));
		}
	}
}

void UMurimSettingsModalWidget::SetMouseLookSensitivity(float NewSensitivity)
{
	ApplyCameraSliderSetting(&FMurimCameraUserSettings::MouseLookSensitivity, NewSensitivity, FVector2D(0.25, 2.50),
	                         SensitivitySlider, SensitivityValueText);
}

void UMurimSettingsModalWidget::SetBaseFlightSpeedCmPerSec(float NewSpeed)
{
	ApplyCameraSliderSetting(&FMurimCameraUserSettings::BaseFlightSpeedCmPerSec, NewSpeed, FVector2D(300.0, 1800.0),
	                         BaseFlightSpeedSlider, BaseFlightSpeedValueText);
}

/** Shows what is saved, so that a clamped or rejected value never stays on screen. */
void UMurimSettingsModalWidget::RefreshHeroRows()
{
	const UMurimUserSettings* Settings = UMurimUserSettings::Get();
	if (!Settings)
	{
		return;
	}
	const FMurimHeroUserSettings Hero = Settings->GetHeroUserSettings();
	const bool bPrevSuppress = bSuppressUiCallbacks;
	bSuppressUiCallbacks = true;
	if (HeroFovSlider && HeroFovValueText)
	{
		HeroFovSlider->SetValue(Hero.FovDeg);
		HeroFovValueText->SetText(
		    FText::FromString(FString::Printf(TEXT("%d\u00B0"), FMath::RoundToInt(Hero.FovDeg))));
	}
	if (HeroDistanceSlider && HeroDistanceValueText)
	{
		HeroDistanceSlider->SetValue(Hero.DistanceScale);
		HeroDistanceValueText->SetText(
		    FText::FromString(FString::Printf(TEXT("%.2f m"), Hero.DistanceScale * RestDistanceM)));
	}
	SyncCameraToggleUi(HeroRecenterCheckbox, HeroRecenterStatusText, Hero.bRecenter);
	SyncCameraToggleUi(HeroLeftShoulderCheckbox, HeroLeftShoulderStatusText, Hero.bLeftShoulder);
	SyncCameraToggleUi(HeroMotionBlurCheckbox, HeroMotionBlurStatusText, Hero.bMotionBlur);
	SyncCameraToggleUi(HeroSprintToggleCheckbox, HeroSprintToggleStatusText, Hero.bSprintToggle);
	bSuppressUiCallbacks = bPrevSuppress;
}

void UMurimSettingsModalWidget::SaveHeroSetting(TFunctionRef<void(FMurimHeroUserSettings&)> Change)
{
	if (UMurimUserSettings* Settings = UMurimUserSettings::Get())
	{
		FMurimHeroUserSettings Next = Settings->GetHeroUserSettings();
		Change(Next);
		Settings->SetHeroUserSettings(Next, ConfigIniOverride);
	}
	RefreshHeroRows();
}

void UMurimSettingsModalWidget::SetHeroFovDeg(float NewFovDeg)
{
	SaveHeroSetting([NewFovDeg](FMurimHeroUserSettings& Hero) { Hero.FovDeg = FMath::RoundToFloat(NewFovDeg); });
}

void UMurimSettingsModalWidget::SetHeroDistanceScale(float NewScale)
{
	SaveHeroSetting([NewScale](FMurimHeroUserSettings& Hero) { Hero.DistanceScale = NewScale; });
}

void UMurimSettingsModalWidget::SetHeroRecenter(bool bEnabled)
{
	SaveHeroSetting([bEnabled](FMurimHeroUserSettings& Hero) { Hero.bRecenter = bEnabled; });
}

void UMurimSettingsModalWidget::SetHeroLeftShoulder(bool bEnabled)
{
	SaveHeroSetting([bEnabled](FMurimHeroUserSettings& Hero) { Hero.bLeftShoulder = bEnabled; });
}

void UMurimSettingsModalWidget::SetHeroMotionBlur(bool bEnabled)
{
	SaveHeroSetting([bEnabled](FMurimHeroUserSettings& Hero) { Hero.bMotionBlur = bEnabled; });
}

void UMurimSettingsModalWidget::SetHeroSprintToggle(bool bEnabled)
{
	SaveHeroSetting([bEnabled](FMurimHeroUserSettings& Hero) { Hero.bSprintToggle = bEnabled; });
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
	return Settings && Settings->HasPendingDisplayOrGraphicsChanges(BuildPendingDisplayGraphics());
}

bool UMurimSettingsModalWidget::IsResolutionDropdownEnabled() const
{
	return UMurimUserSettings::IsResolutionDropdownEnabled(PendingWindowMode);
}

bool UMurimSettingsModalWidget::IsRenderScaleSliderEnabled() const
{
	return UMurimUserSettings::IsRenderScaleSliderEnabled(PendingUpscalerMode);
}

FString UMurimSettingsModalWidget::GetSensitivityReadoutText() const
{
	return SensitivityValueText ? SensitivityValueText->GetText().ToString() : TEXT("1.00");
}

FString UMurimSettingsModalWidget::GetBaseFlightSpeedReadoutText() const
{
	return BaseFlightSpeedValueText ? BaseFlightSpeedValueText->GetText().ToString() : TEXT("600 cm/s");
}

FString UMurimSettingsModalWidget::GetInvertLookYStatusText() const
{
	return InvertLookYStatusText ? InvertLookYStatusText->GetText().ToString() : TEXT("OFF");
}

FString UMurimSettingsModalWidget::GetRenderScaleReadoutText() const
{
	return RenderScaleValueText ? RenderScaleValueText->GetText().ToString() : TEXT("100%");
}

FString UMurimSettingsModalWidget::GetSharpnessReadoutText() const
{
	return UpscalerSharpnessValueText ? UpscalerSharpnessValueText->GetText().ToString() : TEXT("0.35");
}

FString UMurimSettingsModalWidget::GetVSyncStatusText() const
{
	return VSyncStatusText ? VSyncStatusText->GetText().ToString() : TEXT("ON");
}

UWidget* UMurimSettingsModalWidget::GetWindowModeWidget() const
{
	return WindowModeCombo.Get();
}

UWidget* UMurimSettingsModalWidget::GetVSyncWidget() const
{
	return VSyncCheckbox.Get();
}

UWidget* UMurimSettingsModalWidget::GetVSyncStatusWidget() const
{
	return VSyncStatusText.Get();
}

UWidget* UMurimSettingsModalWidget::GetInvertLookYWidget() const
{
	return InvertLookYCheckbox.Get();
}

UWidget* UMurimSettingsModalWidget::GetInvertLookYStatusWidget() const
{
	return InvertLookYStatusText.Get();
}

UWidget* UMurimSettingsModalWidget::GetBaseFlightSpeedWidget() const
{
	return BaseFlightSpeedSlider.Get();
}

UWidget* UMurimSettingsModalWidget::GetBaseFlightSpeedValueWidget() const
{
	return BaseFlightSpeedValueText.Get();
}

TArray<const UWidget*> UMurimSettingsModalWidget::GetHeroSettingWidgets() const
{
	return {HeroFovSlider,          HeroFovValueText,         HeroDistanceSlider,       HeroDistanceValueText,
	        HeroRecenterCheckbox,   HeroRecenterStatusText,   HeroLeftShoulderCheckbox, HeroLeftShoulderStatusText,
	        HeroMotionBlurCheckbox, HeroMotionBlurStatusText, HeroSprintToggleCheckbox, HeroSprintToggleStatusText};
}

FString UMurimSettingsModalWidget::GetHeroFovReadoutText() const
{
	return HeroFovValueText ? HeroFovValueText->GetText().ToString() : TEXT("75\u00B0");
}

FString UMurimSettingsModalWidget::GetHeroDistanceReadoutText() const
{
	return HeroDistanceValueText ? HeroDistanceValueText->GetText().ToString() : TEXT("3.50 m");
}

void UMurimSettingsModalWidget::HandleTabDisplayClicked()
{
	SelectTab(EMurimSettingsTab::Display);
}
void UMurimSettingsModalWidget::HandleTabGraphicsClicked()
{
	SelectTab(EMurimSettingsTab::Graphics);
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

void UMurimSettingsModalWidget::HandleQualityPresetChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingGraphicsPreset(LabelToQualityPreset(SelectedItem));
	}
}

void UMurimSettingsModalWidget::HandleUpscalerModeChanged(FString SelectedItem, ESelectInfo::Type SelectionType)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingUpscalerMode(LabelToUpscaler(SelectedItem));
	}
}

void UMurimSettingsModalWidget::HandleRenderScaleChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingRenderScalePct(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleUpscalerSharpnessChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetPendingUpscalerSharpness(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleInvertLookYChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetInvertLookY(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleSensitivityChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetMouseLookSensitivity(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleBaseFlightSpeedChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetBaseFlightSpeedCmPerSec(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleHeroFovChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroFovDeg(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleHeroDistanceChanged(float NewValue)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroDistanceScale(NewValue);
	}
}

void UMurimSettingsModalWidget::HandleHeroRecenterChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroRecenter(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleHeroLeftShoulderChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroLeftShoulder(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleHeroMotionBlurChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroMotionBlur(bIsChecked);
	}
}

void UMurimSettingsModalWidget::HandleHeroSprintToggleChanged(bool bIsChecked)
{
	if (!bSuppressUiCallbacks)
	{
		SetHeroSprintToggle(bIsChecked);
	}
}

UWidget* UMurimSettingsModalWidget::HandleGenerateDropdownItem(FString Item)
{
	// Keep generated UTextBlocks GC-rooted while their STextBlocks live inside UComboBoxString
	// (UTextBlock::SynchronizeProperties passes a raw &StrikeBrush pointer to STextBlock).
	GeneratedDropdownItems.RemoveAll(
	    [](const TObjectPtr<UTextBlock>& Existing)
	    {
		    if (!Existing)
		    {
			    return true;
		    }
		    const TSharedPtr<SWidget> Cached = Existing->GetCachedWidget();
		    return !Cached.IsValid() || (!Cached->IsParentValid() && Cached.GetSharedReferenceCount() <= 2);
	    });
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	UTextBlock* ItemText = NewObject<UTextBlock>(this);
	ItemText->SetText(FText::FromString(Item));
	ItemText->SetFont(Helper->BuildBodyFontInfo(Helper->GetTheme().BodySmallPt));
	ItemText->SetColorAndOpacity(FSlateColor(Helper->GetTheme().WarmIvoryText));
	GeneratedDropdownItems.Add(ItemText);
	return ItemText;
}

#if !UE_BUILD_SHIPPING
namespace
{
void ApplyCheckboxPreviewState(UMurimUIStyleHelper* Helper, UCheckBox* Box, UTextBlock* Label, EMurimControlState State)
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
} // namespace

void UMurimSettingsModalWidget::PreviewTabs(UMurimUIStyleHelper* Helper, EMurimControlState State)
{
	const EMurimControlState OtherTabState =
	    (State == EMurimControlState::Disabled) ? EMurimControlState::Disabled : EMurimControlState::Idle;
	const struct
	{
		EMurimSettingsTab TabId;
		FMurimInkButtonRefs* Btn;
	} Tabs[] = {
	    {EMurimSettingsTab::Display, &TabDisplayBtn},
	    {EMurimSettingsTab::Graphics, &TabGraphicsBtn},
	    {EMurimSettingsTab::Camera, &TabCameraBtn},
	    {EMurimSettingsTab::ControlsReference, &TabControlsBtn},
	};
	for (const auto& Entry : Tabs)
	{
		Helper->ApplyInkButtonVisualState(*Entry.Btn, (Entry.TabId == ActiveTab) ? State : OtherTabState, false,
		                                  true);
	}
}

void UMurimSettingsModalWidget::PreviewCheckboxes(UMurimUIStyleHelper* Helper, EMurimControlState State)
{
	ApplyCheckboxPreviewState(Helper, VSyncCheckbox, VSyncStatusText, State);
	ApplyCheckboxPreviewState(Helper, InvertLookYCheckbox, InvertLookYStatusText, State);
	ApplyCheckboxPreviewState(Helper, HeroRecenterCheckbox, HeroRecenterStatusText, State);
	ApplyCheckboxPreviewState(Helper, HeroLeftShoulderCheckbox, HeroLeftShoulderStatusText, State);
	ApplyCheckboxPreviewState(Helper, HeroMotionBlurCheckbox, HeroMotionBlurStatusText, State);
	ApplyCheckboxPreviewState(Helper, HeroSprintToggleCheckbox, HeroSprintToggleStatusText, State);
}

void UMurimSettingsModalWidget::PreviewDropdowns(UMurimUIStyleHelper* Helper, EMurimControlState State)
{
	const bool bEnabled = (State != EMurimControlState::Disabled);
	UComboBoxString* Combos[] = {WindowModeCombo, ResolutionCombo, QualityPresetCombo, UpscalerModeCombo};
	const FComboBoxStyle ComboStyle = Helper->BuildComboBoxStyleForState(State);
	for (UComboBoxString* Combo : Combos)
	{
		if (Combo)
		{
			Combo->SetWidgetStyle(ComboStyle);
			Combo->SetIsEnabled(bEnabled);
		}
	}
}

void UMurimSettingsModalWidget::PreviewSliders(UMurimUIStyleHelper* Helper, EMurimControlState State)
{
	const bool bEnabled = (State != EMurimControlState::Disabled);
	const FSliderStyle SliderStyle = Helper->BuildSliderStyleForState(State);
	for (USlider* Slider : GetSliders())
	{
		if (Slider)
		{
			Slider->SetWidgetStyle(SliderStyle);
			Slider->SetIsEnabled(bEnabled);
		}
	}
	const FLinearColor ValueColor = Helper->GetControlVisualSpec(State).TextColor;
	UTextBlock* ValueTexts[] = {SensitivityValueText,       BaseFlightSpeedValueText, RenderScaleValueText,
	                            UpscalerSharpnessValueText, HeroFovValueText,         HeroDistanceValueText};
	for (UTextBlock* ValueText : ValueTexts)
	{
		if (ValueText)
		{
			ValueText->SetColorAndOpacity(FSlateColor(ValueColor));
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
	switch (ControlType)
	{
	case EMurimControlType::ActionButton:
		Helper->ApplyInkButtonVisualState(BackBtn, State, false, true);
		Helper->ApplyInkButtonVisualState(ApplyBtn, State, false, true);
		break;
	case EMurimControlType::TabButton:
		PreviewTabs(Helper, State);
		break;
	case EMurimControlType::CheckboxToggle:
		PreviewCheckboxes(Helper, State);
		break;
	case EMurimControlType::Dropdown:
		PreviewDropdowns(Helper, State);
		break;
	case EMurimControlType::Slider:
		PreviewSliders(Helper, State);
		break;
	default:
		break;
	}
}
#endif
