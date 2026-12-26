#include "UI/MurimTitleScreenWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"

UMurimTitleScreenWidget::UMurimTitleScreenWidget(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bConsumesModalPointer = true;
	SetVisibility(ESlateVisibility::Visible);
}

void UMurimTitleScreenWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	UCanvasPanel* RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("TitleRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	USizeBox* PanelSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TitlePanelSizer"));
	PanelSizer->SetWidthOverride(420.0f);
	if (UCanvasPanelSlot* CanvasSlot = RootCanvas->AddChildToCanvas(PanelSizer))
	{
		CanvasSlot->SetAnchors(FAnchors(0.05f, 0.5f, 0.05f, 0.5f));
		CanvasSlot->SetAlignment(FVector2D(0.0f, 0.5f));
		CanvasSlot->SetAutoSize(true);
	}

	TitlePanelBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TitlePanelBorder"));
	TitlePanelBorder->SetPadding(FMargin(28.0f, 32.0f));
	PanelSizer->AddChild(TitlePanelBorder);

	UVerticalBox* Stack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TitleStack"));
	TitlePanelBorder->SetContent(Stack);

	WordmarkImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("TitleWordmarkImage"));
	if (UVerticalBoxSlot* ImgSlot = Stack->AddChildToVerticalBox(WordmarkImage))
	{
		ImgSlot->SetHorizontalAlignment(HAlign_Center);
		ImgSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 8.0f));
	}

	WordmarkFallbackText = Helper->ConstructStyledText(WidgetTree, TEXT("TitleWordmarkText"), TEXT("THE WINDS OF MURIM"), Helper->GetTheme().DisplayTitlePt, true);
	if (UVerticalBoxSlot* TextSlot = Stack->AddChildToVerticalBox(WordmarkFallbackText))
	{
		TextSlot->SetHorizontalAlignment(HAlign_Center);
		TextSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 12.0f));
	}

	UImage* DividerPtr = nullptr;
	DividerSizer = Helper->ConstructDividerLine(WidgetTree, TEXT("TitleDivider"), 340.0f, &DividerPtr);
	DividerImage = DividerPtr;
	if (UVerticalBoxSlot* DivSlot = Stack->AddChildToVerticalBox(DividerSizer))
	{
		DivSlot->SetHorizontalAlignment(HAlign_Center);
		DivSlot->SetPadding(FMargin(0.0f, 0.0f, 0.0f, 20.0f));
	}

	const int32 BtnPt = Helper->GetTheme().BodyHudPt + 2;
	StartBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TitleStartButton"), TEXT("Start"), BtnPt);
	SettingsBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TitleSettingsButton"), TEXT("Settings"), BtnPt);
	QuitBtn = Helper->ConstructInkButton(WidgetTree, TEXT("TitleQuitButton"), TEXT("Quit"), BtnPt);
	const FMurimInkButtonRefs* Buttons[] = {&StartBtn, &SettingsBtn, &QuitBtn};
	for (const FMurimInkButtonRefs* Btn : Buttons)
	{
		if (UVerticalBoxSlot* BtnSlot = Stack->AddChildToVerticalBox(Btn->OuterFrame))
		{
			BtnSlot->SetHorizontalAlignment(HAlign_Fill);
			BtnSlot->SetPadding(FMargin(0.0f, 6.0f));
		}
	}

	LoadingCover = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TitleLoadingCover"));
	LoadingCover->SetHorizontalAlignment(HAlign_Center);
	LoadingCover->SetVerticalAlignment(VAlign_Center);
	LoadingCover->SetVisibility(ESlateVisibility::Collapsed);
	LoadingCover->SetContent(Helper->ConstructStyledText(WidgetTree, TEXT("TitleLoadingText"),
	    TEXT("Preparing the city. The first launch takes the longest."), BtnPt, true));
	if (UCanvasPanelSlot* CoverSlot = RootCanvas->AddChildToCanvas(LoadingCover))
	{
		CoverSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
		CoverSlot->SetOffsets(FMargin(0.0f));
	}
}

void UMurimTitleScreenWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (TitlePanelBorder)
	{
		TitlePanelBorder->SetBrush(Helper->MakeNineSliceBrush(
			Theme.TitlePanelPath,
			Theme.TitlePanelMargin,
			Theme.PanelSlate,
			Theme.BronzeGold,
			2.0f));
	}
	const bool bHasWordmarkTex = Helper->ResolveTexture(Theme.TitleWordmarkPath) != nullptr;
	if (WordmarkImage)
	{
		WordmarkImage->SetBrush(Helper->MakeImageBrush(Theme.TitleWordmarkPath, FVector2D(360.0, 90.0), FLinearColor::White));
		WordmarkImage->SetVisibility(bHasWordmarkTex ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
	}
	if (WordmarkFallbackText)
	{
		WordmarkFallbackText->SetFont(Helper->BuildDisplayFontInfo(Theme.DisplayTitlePt));
		WordmarkFallbackText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
		WordmarkFallbackText->SetVisibility(bHasWordmarkTex ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);
	}
	if (LoadingCover)
	{
		LoadingCover->SetBrushColor(FLinearColor(Theme.PressedInk.R, Theme.PressedInk.G, Theme.PressedInk.B, 1.0f));
	}
	if (DividerImage)
	{
		DividerImage->SetBrush(Helper->MakeImageBrush(Theme.DividerLinePath, FVector2D(340.0, 18.0), FLinearColor::White));
	}

	Helper->ApplyInkButtonVisualState(StartBtn, EMurimControlState::Idle, true);
	Helper->ApplyInkButtonVisualState(SettingsBtn, EMurimControlState::Idle, true);
	Helper->ApplyInkButtonVisualState(QuitBtn, EMurimControlState::Idle, true);
}

void UMurimTitleScreenWidget::NativeConstruct()
{
	Super::NativeConstruct();
	if (StartBtn.Button)
	{
		StartBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimTitleScreenWidget::HandleStartClicked);
	}
	if (SettingsBtn.Button)
	{
		SettingsBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimTitleScreenWidget::HandleSettingsClicked);
	}
	if (QuitBtn.Button)
	{
		QuitBtn.Button->OnClicked.AddUniqueDynamic(this, &UMurimTitleScreenWidget::HandleQuitClicked);
	}
}

void UMurimTitleScreenWidget::NativeDestruct()
{
	if (StartBtn.Button)
	{
		StartBtn.Button->OnClicked.RemoveAll(this);
	}
	if (SettingsBtn.Button)
	{
		SettingsBtn.Button->OnClicked.RemoveAll(this);
	}
	if (QuitBtn.Button)
	{
		QuitBtn.Button->OnClicked.RemoveAll(this);
	}
	Super::NativeDestruct();
}

FString UMurimTitleScreenWidget::GetWordmarkTitleText() const
{
	return WordmarkFallbackText ? WordmarkFallbackText->GetText().ToString() : TEXT("THE WINDS OF MURIM");
}

void UMurimTitleScreenWidget::SetLoadingCover(bool bShown)
{
	if (LoadingCover)
	{
		LoadingCover->SetVisibility(bShown ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
}

void UMurimTitleScreenWidget::ClickStart()
{
	HandleStartClicked();
}

void UMurimTitleScreenWidget::ClickSettings()
{
	HandleSettingsClicked();
}

void UMurimTitleScreenWidget::ClickQuit()
{
	HandleQuitClicked();
}

void UMurimTitleScreenWidget::HandleStartClicked()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->StartNewSession();
		}
	}
}

void UMurimTitleScreenWidget::HandleSettingsClicked()
{
	if (UWorld* World = GetWorld())
	{
		if (AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			GM->OpenSettingsModal(EMurimModalCaller::TitleScreen);
		}
	}
}

void UMurimTitleScreenWidget::HandleQuitClicked()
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
void UMurimTitleScreenWidget::SetPlaytestActionPreviewState(EMurimControlState State)
{
	if (UMurimUIStyleHelper* Helper = GetStyleHelper())
	{
		Helper->ApplyInkButtonVisualState(SettingsBtn, State, false, true);
	}
}
#endif
