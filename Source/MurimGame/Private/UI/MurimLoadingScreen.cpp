#include "UI/MurimLoadingScreen.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Engine/Texture2D.h"
#include "Math/UnrealMathUtility.h"
#include "UI/MurimUIHelpers.h"

void UMurimLoadingScreen::NativeOnInitialized()
{
    Super::NativeOnInitialized();
    EnsureWidgetTreeBuilt();
}

TSharedRef<SWidget> UMurimLoadingScreen::RebuildWidget()
{
    EnsureWidgetTreeBuilt();
    return Super::RebuildWidget();
}

void UMurimLoadingScreen::NativeConstruct()
{
    Super::NativeConstruct();
    SetVisibility(ESlateVisibility::Visible);
    if (LoadingMarkImage)
    {
        LoadingMarkImage->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
        LoadingMarkImage->SetRenderTransformAngle(RotationAngleDeg);
    }
}

void UMurimLoadingScreen::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
    Super::NativeTick(MyGeometry, InDeltaTime);

    RotationAngleDeg = FMath::Fmod(RotationAngleDeg + RotationDegPerSec * FMath::Max(0.0f, InDeltaTime), 360.0f);
    if (LoadingMarkImage)
    {
        LoadingMarkImage->SetRenderTransformAngle(RotationAngleDeg);
    }
}

bool UMurimLoadingScreen::NativeSupportsKeyboardFocus() const
{
    return false;
}

FReply UMurimLoadingScreen::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    (void)InMouseEvent;
    return FReply::Handled();
}

FReply UMurimLoadingScreen::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
    (void)InGeometry;
    return MurimUI::HandlePanelMouseButtonDown(InMouseEvent);
}

void UMurimLoadingScreen::EnsureWidgetTreeBuilt()
{
    if (!WidgetTree || WidgetTree->RootWidget)
    {
        return;
    }

    RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
    RootCanvas->SetVisibility(ESlateVisibility::Visible);
    WidgetTree->RootWidget = RootCanvas;

    LoadingBackground = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LoadingBackground"));
    LoadingBackground->SetVisibility(ESlateVisibility::Visible);
    LoadingBackground->SetBrush(MurimUI::MakeSolidColorBrush(MurimUI::GetPaperToneColor()));
    if (UCanvasPanelSlot* BgSlot = RootCanvas->AddChildToCanvas(LoadingBackground))
    {
        BgSlot->SetAnchors(FAnchors(0.0f, 0.0f, 1.0f, 1.0f));
        BgSlot->SetOffsets(FMargin(0.0f));
    }

    LoadingMarkImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("LoadingMarkImage"));
    LoadingMarkImage->SetVisibility(ESlateVisibility::HitTestInvisible);
    UTexture2D* MarkTex = MurimUI::LoadOptionalTexture(TEXT("/Game/UI/Art/T_UI_LoadingMark"));
    LoadingMarkImage->SetBrush(
        MurimUI::MakeImageBrush(MarkTex, FVector2D(LoadingMarkSize, LoadingMarkSize), MurimUI::GetInkColor()));
    LoadingMarkImage->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
    MurimUI::AddAnchoredWidgetToCanvas(RootCanvas, LoadingMarkImage,
                                       {FAnchors(0.5f, 0.5f, 0.5f, 0.5f), FVector2D(0.5f, 0.5f), FVector2D(0.0f, 0.0f),
                                        FVector2D(LoadingMarkSize, LoadingMarkSize)});
}
