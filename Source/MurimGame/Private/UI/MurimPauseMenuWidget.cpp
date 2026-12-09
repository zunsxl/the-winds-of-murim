#include "UI/MurimPauseMenuWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"

namespace
{
	void AddCenteredBoxChild(UVerticalBox* Stack, UWidget* Child, const FMargin& Pad)
	{
		if (UVerticalBoxSlot* BoxSlot = Stack->AddChildToVerticalBox(Child))
		{
			BoxSlot->SetHorizontalAlignment(HAlign_Center);
			BoxSlot->SetPadding(Pad);
		}
	}
}

UMurimPauseMenuWidget::UMurimPauseMenuWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bConsumesModalPointer = true;
	SetVisibility(ESlateVisibility::Visible);
}

void UMurimPauseMenuWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	UOverlay* RootOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseRootOverlay"));
	WidgetTree->RootWidget = RootOverlay;

	DimBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PauseDimBackdrop"));
	DimBackdrop->SetVisibility(ESlateVisibility::Visible);
	if (UOverlaySlot* BgSlot = RootOverlay->AddChildToOverlay(DimBackdrop))
	{
		BgSlot->SetHorizontalAlignment(HAlign_Fill);
		BgSlot->SetVerticalAlignment(VAlign_Fill);
	}

	USizeBox* Sizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PauseModalSizer"));
	Sizer->SetWidthOverride(420.0f);
	if (UOverlaySlot* ModalSlot = RootOverlay->AddChildToOverlay(Sizer))
	{
		ModalSlot->SetHorizontalAlignment(HAlign_Center);
		ModalSlot->SetVerticalAlignment(VAlign_Center);
	}

	ModalFrameBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PauseModalFrame"));
	ModalFrameBorder->SetPadding(FMargin(28.0f, 28.0f));
	Sizer->AddChild(ModalFrameBorder);

	UVerticalBox* Stack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseMenuStack"));
	ModalFrameBorder->SetContent(Stack);

	HeaderText = Helper->ConstructStyledText(WidgetTree, TEXT("PauseHeaderText"), TEXT("SYSTEM MENU"), Helper->GetTheme().DisplayModalHeaderPt, true);
	AddCenteredBoxChild(Stack, HeaderText, FMargin(0.0f, 0.0f, 0.0f, 10.0f));

	UImage* DividerPtr = nullptr;
	DividerSizer = Helper->ConstructDividerLine(WidgetTree, TEXT("PauseDivider"), 340.0f, &DividerPtr);
	DividerImage = DividerPtr;
	AddCenteredBoxChild(Stack, DividerSizer, FMargin(0.0f, 0.0f, 0.0f, 16.0f));

	const int32 BtnPt = Helper->GetTheme().BodyHudPt;
	ResumeBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PauseResumeBtn"), TEXT("Resume"), BtnPt);
	SettingsBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PauseSettingsBtn"), TEXT("Settings & Controls"), BtnPt);
	ReturnToTitleBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PauseReturnBtn"), TEXT("Return to Title"), BtnPt);
	QuitBtn = Helper->ConstructInkButton(WidgetTree, TEXT("PauseQuitBtn"), TEXT("Quit"), BtnPt);

	const FMurimInkButtonRefs* Buttons[] = {&ResumeBtn, &SettingsBtn, &ReturnToTitleBtn, &QuitBtn};
	for (const FMurimInkButtonRefs* Btn : Buttons)
	{
		if (UVerticalBoxSlot* BtnSlot = Stack->AddChildToVerticalBox(Btn->OuterFrame))
		{
			BtnSlot->SetHorizontalAlignment(HAlign_Fill);
			BtnSlot->SetPadding(FMargin(0.0f, 5.0f));
		}
	}
}

void UMurimPauseMenuWidget::ApplyThemeStyles()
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
		ModalFrameBorder->SetBrush(Helper->MakeNineSliceBrush(
			Theme.ModalFramePath,
			Theme.ModalFrameMargin,
			Theme.PanelSlate,
			Theme.BronzeGold,
			2.0f));
	}
	if (HeaderText)
	{
		HeaderText->SetFont(Helper->BuildDisplayFontInfo(Theme.DisplayModalHeaderPt));
		HeaderText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	}
	if (DividerImage)
	{
		DividerImage->SetBrush(Helper->MakeImageBrush(Theme.DividerLinePath, FVector2D(340.0, 18.0), FLinearColor::White));
	}

	Helper->ApplyInkButtonVisualState(ResumeBtn, EMurimControlState::Idle, false);
	Helper->ApplyInkButtonVisualState(SettingsBtn, EMurimControlState::Idle, false);
	Helper->ApplyInkButtonVisualState(ReturnToTitleBtn, EMurimControlState::Idle, false);
	Helper->ApplyInkButtonVisualState(QuitBtn, EMurimControlState::Idle, false);
}

void UMurimPauseMenuWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (ResumeBtn.Button)
	{
		ResumeBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPauseMenuWidget::ClickResume);
	}
	if (SettingsBtn.Button)
	{
		SettingsBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPauseMenuWidget::ClickSettings);
	}
	if (ReturnToTitleBtn.Button)
	{
		ReturnToTitleBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPauseMenuWidget::ClickReturnToTitle);
	}
	if (QuitBtn.Button)
	{
		QuitBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimPauseMenuWidget::ClickQuit);
	}
}

void UMurimPauseMenuWidget::NativeDestruct()
{
	if (ResumeBtn.Button)
	{
		ResumeBtn.Button->OnClicked.RemoveAll(this);
	}
	if (SettingsBtn.Button)
	{
		SettingsBtn.Button->OnClicked.RemoveAll(this);
	}
	if (ReturnToTitleBtn.Button)
	{
		ReturnToTitleBtn.Button->OnClicked.RemoveAll(this);
	}
	if (QuitBtn.Button)
	{
		QuitBtn.Button->OnClicked.RemoveAll(this);
	}
	Super::NativeDestruct();
}

void UMurimPauseMenuWidget::ClickResume()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->ClosePauseMenu();
		}
	}
}

void UMurimPauseMenuWidget::ClickSettings()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->OpenSettingsModal(EMurimModalCaller::PauseMenu);
		}
	}
}

void UMurimPauseMenuWidget::ClickReturnToTitle()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->ReturnToTitle();
		}
	}
}

void UMurimPauseMenuWidget::ClickQuit()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->RequestQuit();
		}
	}
}

#if !UE_BUILD_SHIPPING
void UMurimPauseMenuWidget::SetPlaytestActionPreviewState(EMurimControlState State)
{
	if (UMurimUIStyleHelper* Helper = GetStyleHelper())
	{
		Helper->ApplyInkButtonVisualState(SettingsBtn, State, false, true);
	}
}
#endif
