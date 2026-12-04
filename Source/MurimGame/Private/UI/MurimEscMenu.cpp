#include "UI/MurimEscMenu.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "UI/MurimUIHelpers.h"

void UMurimEscMenu::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
}

TSharedRef<SWidget> UMurimEscMenu::RebuildWidget()
{
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
    return Super::RebuildWidget();
}

void UMurimEscMenu::NativeConstruct()
{
    Super::NativeConstruct();
    SetVisibility(ESlateVisibility::Visible);
    ConfigureExistingButtons();
    BindButtonClicks();
}

void UMurimEscMenu::NativeDestruct()
{
    UnbindButtonClicks();
    Super::NativeDestruct();
}

bool UMurimEscMenu::NativeSupportsKeyboardFocus() const
{
    return false;
}

FReply UMurimEscMenu::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    (void)InMouseEvent;
    return FReply::Handled();
}

FReply UMurimEscMenu::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    return MurimUI::HandlePanelMouseButtonDown(InMouseEvent);
}

void UMurimEscMenu::HandleResumeClicked()
{
    OnResumeRequested.Broadcast();
}

void UMurimEscMenu::HandleQuitClicked()
{
    OnQuitRequested.Broadcast();
}

UWidget* UMurimEscMenu::GetVeilWidget() const
{
    return VeilBackground;
}

UWidget* UMurimEscMenu::GetMenuSheetWidget() const
{
    return MenuSheetPanel;
}

UButton* UMurimEscMenu::GetResumeButton() const
{
    return ResumeButton;
}

UButton* UMurimEscMenu::GetQuitButton() const
{
    return QuitButton;
}

TArray<UButton*> UMurimEscMenu::GetMenuButtons() const
{
    TArray<UButton*> Out;
    if (ResumeButton)
    {
        Out.Add(ResumeButton);
    }
    if (QuitButton)
    {
        Out.Add(QuitButton);
    }
    return Out;
}

TArray<UTextBlock*> UMurimEscMenu::GetAllTextBlocks() const
{
    TArray<UTextBlock*> Out;
    if (ResumeButtonText)
    {
        Out.Add(ResumeButtonText);
    }
    if (QuitButtonText)
    {
        Out.Add(QuitButtonText);
    }
    return Out;
}

void UMurimEscMenu::EnsureResourcesLoaded()
{
    if (bResourcesLoaded)
    {
        return;
    }
    bResourcesLoaded = true;

    const FLinearColor Paper = MurimUI::GetPaperToneColor();
    const FLinearColor HoverTint = FLinearColor(0.88f, 0.83f, 0.73f, 1.0f);
    const FLinearColor PressedTint = FLinearColor(0.78f, 0.73f, 0.63f, 1.0f);

    UTexture2D* TexNormal = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_MenuButton_Normal"));
    UTexture2D* TexHover = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_MenuButton_Hover"));
    UTexture2D* TexPressed = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_MenuButton_Pressed"));

    const FSlateBrush NormalBrush = MurimUI::MakeNineSliceBrush(TexNormal, 12.0f / 64.0f, Paper);
    const FSlateBrush HoverBrush = MurimUI::MakeNineSliceBrush(TexHover, 12.0f / 64.0f, HoverTint);
    const FSlateBrush PressedBrush = MurimUI::MakeNineSliceBrush(TexPressed, 12.0f / 64.0f, PressedTint);

    MenuButtonStyle = MurimUI::MakeZeroSoundButtonStyle(NormalBrush, HoverBrush, PressedBrush);
}

void UMurimEscMenu::EnsureWidgetTreeBuilt()
{
    if (!WidgetTree || WidgetTree->RootWidget)
    {
        return;
    }

    RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
    RootCanvas->SetVisibility(ESlateVisibility::Visible);
    WidgetTree->RootWidget = RootCanvas;

    VeilBackground = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("VeilBackground"));
    VeilBackground->SetVisibility(ESlateVisibility::Visible);
    VeilBackground->SetBrush(MurimUI::MakeSolidColorBrush(MurimUI::GetVeilColor()));
    if (UCanvasPanelSlot* VeilSlot = RootCanvas->AddChildToCanvas(VeilBackground))
    {
        VeilSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
        VeilSlot->SetOffsets(FMargin(0.0f));
    }

    MenuSheetPanel = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("MenuSheetPanel"));
    MenuSheetPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    MurimUI::AddAnchoredWidgetToCanvas(RootCanvas, MenuSheetPanel,
                                       {FAnchors(0.5f, 0.5f, 0.5f, 0.5f), FVector2D(0.5f, 0.5f), FVector2D(0.0f, 0.0f),
                                        FVector2D(SheetWidth, SheetHeight)});

    MenuSheetBackground = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("MenuSheetBackground"));
    MenuSheetBackground->SetVisibility(ESlateVisibility::Visible);
    UTexture2D* SheetTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_MenuSheet"));
    MenuSheetBackground->SetBrush(MurimUI::MakeNineSliceBrush(SheetTex, 24.0f / 96.0f, MurimUI::GetPaperToneColor()));
    MurimUI::AddWidgetToCanvas(MenuSheetPanel, MenuSheetBackground, FVector2D(0.0f, 0.0f),
                               FVector2D(SheetWidth, SheetHeight));

    CreateMenuButton(TEXT("Resume"), TEXT("Resume"), 48.0f, ResumeButton, ResumeButtonText);
    CreateMenuButton(TEXT("Quit"), TEXT("Quit"), 136.0f, QuitButton, QuitButtonText);
}

void UMurimEscMenu::CreateMenuButton(const TCHAR* Name, const TCHAR* Label, float PosY, TObjectPtr<UButton>& OutButton,
                                     TObjectPtr<UTextBlock>& OutLabel)
{
    const FString BtnName = FString::Printf(TEXT("%sButton"), Name);
    const FString TxtName = FString::Printf(TEXT("%sButtonText"), Name);

    OutButton = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), *BtnName);
    MurimUI::ConfigureNonFocusableButton(OutButton, MenuButtonStyle);
    const float PosX = (SheetWidth - ButtonWidth) * 0.5f;
    MurimUI::AddWidgetToCanvas(MenuSheetPanel, OutButton, FVector2D(PosX, PosY), FVector2D(ButtonWidth, ButtonHeight));

    OutLabel = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), *TxtName);
    OutLabel->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(OutLabel, 24, true, MurimUI::GetInkColor());
    OutLabel->SetJustification(ETextJustify::Center);
    OutLabel->SetText(FText::FromString(Label));
    OutButton->AddChild(OutLabel);
}

void UMurimEscMenu::ConfigureExistingButtons()
{
    MurimUI::ConfigureNonFocusableButton(ResumeButton, MenuButtonStyle);
    MurimUI::ConfigureNonFocusableButton(QuitButton, MenuButtonStyle);
}

void UMurimEscMenu::BindButtonClicks()
{
    if (bButtonsBound)
    {
        return;
    }
    bButtonsBound = true;
    if (ResumeButton)
    {
        ResumeButton->OnClicked.AddDynamic(this, &UMurimEscMenu::HandleResumeClicked);
    }
    if (QuitButton)
    {
        QuitButton->OnClicked.AddDynamic(this, &UMurimEscMenu::HandleQuitClicked);
    }
}

void UMurimEscMenu::UnbindButtonClicks()
{
    if (!bButtonsBound)
    {
        return;
    }
    bButtonsBound = false;
    if (ResumeButton)
    {
        ResumeButton->OnClicked.RemoveDynamic(this, &UMurimEscMenu::HandleResumeClicked);
    }
    if (QuitButton)
    {
        QuitButton->OnClicked.RemoveDynamic(this, &UMurimEscMenu::HandleQuitClicked);
    }
}

#if !UE_BUILD_SHIPPING
FMurimEscMenuSnapshot UMurimEscMenu::GetEscMenuSnapshot() const
{
    FMurimEscMenuSnapshot Snap;
    Snap.bVisible = IsInViewport() && IsVisible();
    Snap.bVeilVisible = VeilBackground && VeilBackground->IsVisible();
    if (VeilBackground)
    {
        Snap.VeilAlpha = VeilBackground->Background.TintColor.GetSpecifiedColor().A;
    }
    const TArray<UButton*> Buttons = GetMenuButtons();
    Snap.ButtonCount = Buttons.Num();
    Snap.bResumeButtonValid = (ResumeButton != nullptr);
    Snap.bQuitButtonValid = (QuitButton != nullptr);
    Snap.bSupportsKeyboardFocus = NativeSupportsKeyboardFocus();
    for (const UButton* Btn : Buttons)
    {
        if (Btn && Btn->GetIsFocusable())
        {
            Snap.bAnyButtonFocusable = true;
        }
    }

    const FIntPoint ViewportSize = MurimUI::ResolveViewportSizeOrDefault(this);
    const MurimUI::FPanelFallbackLayout1080 Layout{SheetWidth, SheetHeight, (1080.0f - SheetHeight) * 0.5f};
    Snap.MenuSheetBounds = MurimUI::ComputeWidgetViewportBounds(this, MenuSheetPanel, ViewportSize, Layout);
    return Snap;
}
#endif
