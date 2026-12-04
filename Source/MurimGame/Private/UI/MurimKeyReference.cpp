#include "UI/MurimKeyReference.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Engine/Texture2D.h"
#include "UI/MurimUIHelpers.h"

#if !UE_BUILD_SHIPPING
#include "Components/ScrollBox.h"
#endif

void UMurimKeyReference::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
}

TSharedRef<SWidget> UMurimKeyReference::RebuildWidget()
{
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
    return Super::RebuildWidget();
}

void UMurimKeyReference::NativeConstruct()
{
    Super::NativeConstruct();
    EnsureResourcesLoaded();
    EnsureWidgetTreeBuilt();
    ConfigureContainerWidgets();
    SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    MurimUI::RegisterPointerBlocker(this, this);
}

void UMurimKeyReference::NativeDestruct()
{
    bPointerOverPanel = false;
    MurimUI::UnregisterPointerBlocker(this, this);
    Super::NativeDestruct();
}

bool UMurimKeyReference::NativeSupportsKeyboardFocus() const
{
    return false;
}

FReply UMurimKeyReference::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    (void)InMouseEvent;
    return FReply::Handled();
}

FReply UMurimKeyReference::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    return MurimUI::HandlePanelMouseButtonDown(InMouseEvent);
}

void UMurimKeyReference::NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    Super::NativeOnMouseEnter(InGeometry, InMouseEvent);
    bPointerOverPanel = true;
}

void UMurimKeyReference::NativeOnMouseLeave(const FPointerEvent& InMouseEvent)
{
    Super::NativeOnMouseLeave(InMouseEvent);
    bPointerOverPanel = false;
}

bool UMurimKeyReference::IsPointerOverPanel() const
{
    return bPointerOverPanel || IsHovered() || (SheetBackground && SheetBackground->IsHovered());
}

#if !UE_BUILD_SHIPPING
bool UMurimKeyReference::ContainsViewportPosition(const FVector2D& ViewportPos, const FIntPoint& ViewportSize) const
{
    const MurimUI::FPanelFallbackLayout1080 Layout{SheetWidth, SheetHeight, SheetTopY};
    return MurimUI::IsViewportPosInsidePanel(this, SheetPanel, ViewportPos, ViewportSize, Layout);
}

FMurimKeyRefSnapshot UMurimKeyReference::GetKeyRefSnapshot() const
{
    FMurimKeyRefSnapshot Snap;
    Snap.bVisible = IsInViewport() && IsVisible();
    Snap.bSupportsKeyboardFocus = NativeSupportsKeyboardFocus();

    if (WidgetTree)
    {
        WidgetTree->ForEachWidget(
            [&Snap](UWidget* Widget)
            {
                if (Cast<UScrollBox>(Widget))
                {
                    Snap.bHasScrollBox = true;
                }
            });
    }

    for (const UTextBlock* Block : GetBuiltHeadingBlocks())
    {
        Snap.Headings.Add(Block->GetText().ToString());
    }
    for (const UTextBlock* Block : GetBuiltInputLabelBlocks())
    {
        Snap.RowInputs.Add(Block->GetText().ToString());
    }
    for (const UTextBlock* Block : GetBuiltDescriptionBlocks())
    {
        Snap.RowDescriptions.Add(Block->GetText().ToString());
    }
    Snap.HeadingCount = Snap.Headings.Num();
    Snap.RowCount = Snap.RowDescriptions.Num();

    const FIntPoint ViewportSize = MurimUI::ResolveViewportSizeOrDefault(this);
    const MurimUI::FPanelFallbackLayout1080 Layout{SheetWidth, SheetHeight, SheetTopY};
    Snap.SheetBounds = MurimUI::ComputeWidgetViewportBounds(this, SheetPanel, ViewportSize, Layout);
    return Snap;
}
#endif

const TArray<FString>& UMurimKeyReference::GetHeadings()
{
    static const TArray<FString> Headings = {
        TEXT("Camera"),
        TEXT("Clock"),
        TEXT("Panels and menu"),
    };
    return Headings;
}

const TArray<FMurimKeyRefRow>& UMurimKeyReference::GetRows()
{
    static const TArray<FMurimKeyRefRow> Rows = {
        {TEXT("Camera"), TEXT("W A S D or arrow keys"), TEXT("Pan"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Camera"), TEXT("Pointer at a screen edge"), TEXT("Pan"), EMurimKeyRefIconKind::ScreenEdge},
        {TEXT("Camera"), TEXT("Shift"), TEXT("Pan faster"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Camera"), TEXT("Q, E"), TEXT("Turn left, turn right"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Camera"), TEXT("Middle-button drag sideways"), TEXT("Turn"), EMurimKeyRefIconKind::MiddleDrag},
        {TEXT("Camera"), TEXT("Middle-button drag up or down"), TEXT("Tilt"), EMurimKeyRefIconKind::MiddleDrag},
        {TEXT("Camera"), TEXT("Mouse wheel"), TEXT("Zoom"), EMurimKeyRefIconKind::Wheel},
        {TEXT("Camera"), TEXT("Home"), TEXT("Return to the starting view"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Clock"), TEXT("Space"), TEXT("Pause or resume"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Clock"), TEXT("1, 2, 3"), TEXT("Ordinary, Fast, Fastest"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Clock"), TEXT("Click Pause"), TEXT("Pause or resume"), EMurimKeyRefIconKind::LeftClick},
        {TEXT("Clock"), TEXT("Click a speed"), TEXT("Choose that speed"), EMurimKeyRefIconKind::LeftClick},
        {TEXT("Panels and menu"), TEXT("F1"), TEXT("Open or close this panel"), EMurimKeyRefIconKind::KeyCap},
        {TEXT("Panels and menu"), TEXT("Esc"), TEXT("Close this panel, or open the menu"),
         EMurimKeyRefIconKind::KeyCap},
        {TEXT("Panels and menu"), TEXT("Click Resume"), TEXT("Close the menu"), EMurimKeyRefIconKind::LeftClick},
        {TEXT("Panels and menu"), TEXT("Click Quit"), TEXT("Close the game"), EMurimKeyRefIconKind::LeftClick},
    };
    return Rows;
}

UWidget* UMurimKeyReference::GetSheetContainer() const
{
    return SheetPanel;
}

UCanvasPanel* UMurimKeyReference::GetContentCanvas() const
{
    return ContentCanvas;
}

TArray<UTextBlock*> UMurimKeyReference::GetBuiltHeadingBlocks() const
{
    TArray<UTextBlock*> Out;
    for (UTextBlock* Block : BuiltHeadingBlocks)
    {
        if (Block)
        {
            Out.Add(Block);
        }
    }
    return Out;
}

TArray<UTextBlock*> UMurimKeyReference::GetBuiltInputLabelBlocks() const
{
    TArray<UTextBlock*> Out;
    for (UTextBlock* Block : BuiltInputLabelBlocks)
    {
        if (Block)
        {
            Out.Add(Block);
        }
    }
    return Out;
}

TArray<UTextBlock*> UMurimKeyReference::GetBuiltDescriptionBlocks() const
{
    TArray<UTextBlock*> Out;
    for (UTextBlock* Block : BuiltDescriptionBlocks)
    {
        if (Block)
        {
            Out.Add(Block);
        }
    }
    return Out;
}

TArray<UTextBlock*> UMurimKeyReference::GetAllTextBlocks() const
{
    TArray<UTextBlock*> Out;
    Out.Append(GetBuiltHeadingBlocks());
    Out.Append(GetBuiltInputLabelBlocks());
    Out.Append(GetBuiltDescriptionBlocks());
    return Out;
}

void UMurimKeyReference::EnsureResourcesLoaded()
{
    if (bResourcesLoaded)
    {
        return;
    }
    bResourcesLoaded = true;

    const FLinearColor Ink = MurimUI::GetInkColor();
    const FLinearColor CapBg = FLinearColor(0.87f, 0.82f, 0.72f, 1.0f);

    UTexture2D* KeyCapTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_KeyCap"));
    KeyCapBrush = MurimUI::MakeNineSliceBrush(KeyCapTex, 12.0f / 48.0f, CapBg);

    PictoWheelBrush = MurimUI::MakeImageBrush(MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Picto_Wheel")),
                                              FVector2D(24.0f, 24.0f), Ink);
    PictoMiddleDragBrush = MurimUI::MakeImageBrush(
        MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Picto_MiddleDrag")), FVector2D(24.0f, 24.0f), Ink);
    PictoLeftClickBrush = MurimUI::MakeImageBrush(
        MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Picto_LeftClick")), FVector2D(24.0f, 24.0f), Ink);
    PictoScreenEdgeBrush = MurimUI::MakeImageBrush(
        MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_Picto_ScreenEdge")), FVector2D(24.0f, 24.0f), Ink);
}

void UMurimKeyReference::EnsureWidgetTreeBuilt()
{
    if (!WidgetTree)
    {
        return;
    }
    if (!WidgetTree->RootWidget)
    {
        BuildFallbackContainer();
    }
    else
    {
        if (!SheetPanel)
        {
            SheetPanel = Cast<UCanvasPanel>(WidgetTree->FindWidget(TEXT("SheetPanel")));
        }
        if (!SheetBackground)
        {
            SheetBackground = Cast<UBorder>(WidgetTree->FindWidget(TEXT("SheetBackground")));
        }
        if (!ContentCanvas)
        {
            ContentCanvas = Cast<UCanvasPanel>(WidgetTree->FindWidget(TEXT("ContentCanvas")));
        }
    }

    if (ContentCanvas && BuiltHeadingBlocks.IsEmpty())
    {
        ContentCanvas->ClearChildren();
        BuildSectionRows();
    }
}

void UMurimKeyReference::BuildFallbackContainer()
{
    RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
    RootCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    WidgetTree->RootWidget = RootCanvas;

    SheetPanel = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SheetPanel"));
    SheetPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    MurimUI::AddAnchoredWidgetToCanvas(RootCanvas, SheetPanel,
                                       {FAnchors(0.5f, 0.0f, 0.5f, 0.0f), FVector2D(0.5f, 0.0f),
                                        FVector2D(0.0f, SheetTopY), FVector2D(SheetWidth, SheetHeight)});

    SheetBackground = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SheetBackground"));
    SheetBackground->SetVisibility(ESlateVisibility::Visible);
    UTexture2D* SheetTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_KeyRefSheet"));
    SheetBackground->SetBrush(MurimUI::MakeNineSliceBrush(SheetTex, 24.0f / 96.0f, MurimUI::GetPaperToneColor()));
    MurimUI::AddWidgetToCanvas(SheetPanel, SheetBackground, FVector2D(0.0f, 0.0f), FVector2D(SheetWidth, SheetHeight));

    ContentCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("ContentCanvas"));
    ContentCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    MurimUI::AddWidgetToCanvas(SheetPanel, ContentCanvas, FVector2D(PaddingX, PaddingY),
                               FVector2D(SheetWidth - 2.0f * PaddingX, SheetHeight - 2.0f * PaddingY));
}

void UMurimKeyReference::ConfigureContainerWidgets()
{
    if (RootCanvas)
    {
        RootCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    }
    if (SheetPanel)
    {
        SheetPanel->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    }
    if (SheetBackground)
    {
        SheetBackground->SetVisibility(ESlateVisibility::Visible);
    }
    if (ContentCanvas)
    {
        ContentCanvas->SetVisibility(ESlateVisibility::SelfHitTestInvisible);
    }
}

void UMurimKeyReference::BuildSectionRows()
{
    BuiltHeadingBlocks.Reset();
    BuiltInputLabelBlocks.Reset();
    BuiltDescriptionBlocks.Reset();

    const TArray<FString>& Headings = GetHeadings();
    const TArray<FMurimKeyRefRow>& Rows = GetRows();

    float CursorY = 0.0f;
    for (int32 SectionIdx = 0; SectionIdx < Headings.Num(); ++SectionIdx)
    {
        if (SectionIdx > 0)
        {
            CursorY += SectionGap;
        }
        AddHeadingWidget(Headings[SectionIdx], CursorY, SectionIdx);
        CursorY += HeadingHeight;

        for (int32 RowIdx = 0; RowIdx < Rows.Num(); ++RowIdx)
        {
            if (Rows[RowIdx].Heading == Headings[SectionIdx])
            {
                AddRowWidget(Rows[RowIdx], CursorY, RowIdx);
                CursorY += RowHeight;
            }
        }
    }
}

void UMurimKeyReference::AddHeadingWidget(const FString& HeadingText, float PosY, int32 Index)
{
    const FString Name = FString::Printf(TEXT("Heading_%d"), Index);
    UTextBlock* HeadingBlock = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), *Name);
    HeadingBlock->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(HeadingBlock, 22, true, MurimUI::GetInkColor());
    HeadingBlock->SetText(FText::FromString(HeadingText));

    const float InnerWidth = SheetWidth - 2.0f * PaddingX;
    MurimUI::AddWidgetToCanvas(ContentCanvas, HeadingBlock, FVector2D(0.0f, PosY),
                               FVector2D(InnerWidth, HeadingHeight));
    BuiltHeadingBlocks.Add(HeadingBlock);
}

void UMurimKeyReference::AddRowWidget(const FMurimKeyRefRow& Row, float PosY, int32 Index)
{
    UWidget* Indicator = BuildInputIndicator(Row, Index);
    MurimUI::AddWidgetToCanvas(ContentCanvas, Indicator, FVector2D(0.0f, PosY), FVector2D(420.0f, RowHeight));

    const FString DescName = FString::Printf(TEXT("Desc_%d"), Index);
    UTextBlock* DescBlock = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), *DescName);
    DescBlock->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(DescBlock, 20, false, MurimUI::GetInkColor());
    DescBlock->SetText(FText::FromString(Row.Description));

    const float InnerWidth = SheetWidth - 2.0f * PaddingX;
    MurimUI::AddWidgetToCanvas(ContentCanvas, DescBlock, FVector2D(440.0f, PosY + 2.0f),
                               FVector2D(InnerWidth - 440.0f, RowHeight - 4.0f));
    BuiltDescriptionBlocks.Add(DescBlock);
}

UWidget* UMurimKeyReference::BuildInputIndicator(const FMurimKeyRefRow& Row, int32 Index)
{
    const FString BoxName = FString::Printf(TEXT("InputRow_%d"), Index);
    UHorizontalBox* Box = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *BoxName);
    Box->SetVisibility(ESlateVisibility::HitTestInvisible);

    const FString LabelName = FString::Printf(TEXT("InputLabel_%d"), Index);
    UTextBlock* LabelBlock = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), *LabelName);
    LabelBlock->SetVisibility(ESlateVisibility::HitTestInvisible);
    MurimUI::ApplyTextAppearance(LabelBlock, 20, false, MurimUI::GetInkColor());
    LabelBlock->SetText(FText::FromString(Row.InputLabel));
    BuiltInputLabelBlocks.Add(LabelBlock);

    if (Row.IconKind == EMurimKeyRefIconKind::KeyCap)
    {
        const FString SizeName = FString::Printf(TEXT("KeyCapSize_%d"), Index);
        USizeBox* CapSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *SizeName);
        CapSize->SetHeightOverride(26.0f);

        const FString CapName = FString::Printf(TEXT("KeyCap_%d"), Index);
        UBorder* CapBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *CapName);
        CapBorder->SetBrush(KeyCapBrush);
        CapBorder->SetPadding(FMargin(10.0f, 0.0f));
        CapBorder->SetHorizontalAlignment(HAlign_Center);
        CapBorder->SetVerticalAlignment(VAlign_Center);
        CapBorder->AddChild(LabelBlock);
        CapSize->AddChild(CapBorder);

        if (UHorizontalBoxSlot* CapSlot = Box->AddChildToHorizontalBox(CapSize))
        {
            CapSlot->SetVerticalAlignment(VAlign_Center);
        }
        return Box;
    }

    const FString IconName = FString::Printf(TEXT("Picto_%d"), Index);
    UImage* IconImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *IconName);
    IconImage->SetVisibility(ESlateVisibility::HitTestInvisible);
    IconImage->SetBrush(GetPictogramBrush(Row.IconKind));
    if (UHorizontalBoxSlot* IconSlot = Box->AddChildToHorizontalBox(IconImage))
    {
        IconSlot->SetVerticalAlignment(VAlign_Center);
        IconSlot->SetPadding(FMargin(0.0f, 0.0f, 10.0f, 0.0f));
    }
    if (UHorizontalBoxSlot* LabelSlot = Box->AddChildToHorizontalBox(LabelBlock))
    {
        LabelSlot->SetVerticalAlignment(VAlign_Center);
    }
    return Box;
}

FSlateBrush UMurimKeyReference::GetPictogramBrush(EMurimKeyRefIconKind Kind) const
{
    switch (Kind)
    {
        case EMurimKeyRefIconKind::ScreenEdge:
            return PictoScreenEdgeBrush;
        case EMurimKeyRefIconKind::MiddleDrag:
            return PictoMiddleDragBrush;
        case EMurimKeyRefIconKind::Wheel:
            return PictoWheelBrush;
        case EMurimKeyRefIconKind::LeftClick:
            return PictoLeftClickBrush;
        default:
            return KeyCapBrush;
    }
}
