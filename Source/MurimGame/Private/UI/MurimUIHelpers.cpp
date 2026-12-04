#include "UI/MurimUIHelpers.h"

#include "Blueprint/UserWidget.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/TextBlock.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Misc/PackageName.h"
#include "Player/MurimPlayerController.h"
#include "Sound/SlateSound.h"
#include "Styling/CoreStyle.h"

#if !UE_BUILD_SHIPPING
#include "Engine/GameViewportClient.h"
#include "Layout/Geometry.h"
#include "Layout/SlateRect.h"
#endif

namespace MurimUI
{
namespace
{
FString BuildObjectPath(const TCHAR* PackagePath)
{
    const FString PackageStr(PackagePath);
    const FString AssetName = FPackageName::GetShortName(PackageStr);
    return FString::Printf(TEXT("%s.%s"), *PackageStr, *AssetName);
}
} // namespace

FLinearColor GetPaperToneColor()
{
    return FLinearColor(FColor(0xF4, 0xED, 0xDB, 0xFF));
}

FLinearColor GetVeilColor()
{
    const FLinearColor Paper = GetPaperToneColor();
    return FLinearColor(Paper.R, Paper.G, Paper.B, 0.5f);
}

FLinearColor GetInkColor()
{
    return FLinearColor(FColor(0x2D, 0x30, 0x2D, 0xFF));
}

UTexture2D* LoadOptionalTexture(const TCHAR* AssetPath)
{
    if (!AssetPath || !FPackageName::DoesPackageExist(AssetPath))
    {
        return nullptr;
    }
    const FString ObjectPath = BuildObjectPath(AssetPath);
    return LoadObject<UTexture2D>(nullptr, *ObjectPath);
}

UFont* LoadInterfaceFont()
{
    static const TCHAR* const FontPackage = TEXT("/Game/UI/Fonts/F_Interface");
    if (!FPackageName::DoesPackageExist(FontPackage))
    {
        return nullptr;
    }
    return LoadObject<UFont>(nullptr, TEXT("/Game/UI/Fonts/F_Interface.F_Interface"));
}

FSlateFontInfo MakeInterfaceFontInfo(int32 SizePx, bool bBold)
{
    const float SizePt = static_cast<float>(SizePx) * ReferenceScalePtPerPx;
    const FName TypefaceName = bBold ? FName(TEXT("Bold")) : FName(TEXT("Regular"));
    if (UFont* InterfaceFont = LoadInterfaceFont())
    {
        return FSlateFontInfo(InterfaceFont, SizePt, TypefaceName);
    }

    FSlateFontInfo Fallback = FCoreStyle::GetDefaultFontStyle(TypefaceName, FMath::RoundToInt32(SizePt));
    Fallback.Size = SizePt;
    Fallback.TypefaceFontName = TypefaceName;
    return Fallback;
}

FSlateBrush MakeSolidColorBrush(const FLinearColor& Color)
{
    FSlateBrush Brush;
    Brush.DrawAs = ESlateBrushDrawType::Box;
    Brush.TintColor = FSlateColor(Color);
    return Brush;
}

FSlateBrush MakeNineSliceBrush(UTexture2D* Texture, float NormalizedMargin, const FLinearColor& FallbackColor)
{
    if (!Texture)
    {
        return MakeSolidColorBrush(FallbackColor);
    }

    FSlateBrush Brush;
    Brush.SetResourceObject(Texture);
    Brush.ImageSize = FVector2D(Texture->GetSizeX(), Texture->GetSizeY());
    Brush.DrawAs = ESlateBrushDrawType::Box;
    Brush.Margin = FMargin(NormalizedMargin);
    Brush.TintColor = FSlateColor(FLinearColor::White);
    return Brush;
}

FSlateBrush MakeImageBrush(UTexture2D* Texture, const FVector2D& ImageSize, const FLinearColor& FallbackColor)
{
    FSlateBrush Brush;
    if (Texture)
    {
        Brush.SetResourceObject(Texture);
        Brush.TintColor = FSlateColor(FLinearColor::White);
    }
    else
    {
        Brush.TintColor = FSlateColor(FallbackColor);
    }
    Brush.ImageSize = ImageSize;
    Brush.DrawAs = ESlateBrushDrawType::Image;
    return Brush;
}

FButtonStyle MakeZeroSoundButtonStyle(const FSlateBrush& NormalBrush, const FSlateBrush& HoverBrush,
                                      const FSlateBrush& PressedBrush)
{
    FButtonStyle Style;
    Style.SetNormal(NormalBrush);
    Style.SetHovered(HoverBrush);
    Style.SetPressed(PressedBrush);
    Style.SetDisabled(NormalBrush);
    Style.SetNormalPadding(FMargin(0.0f));
    Style.SetPressedPadding(FMargin(0.0f));
    Style.SetPressedSound(FSlateSound());
    Style.SetHoveredSound(FSlateSound());
    return Style;
}

void ConfigureNonFocusableButton(UButton* Button, const FButtonStyle& Style)
{
    if (!Button)
    {
        return;
    }
    Button->SetStyle(Style);
    PRAGMA_DISABLE_DEPRECATION_WARNINGS
    Button->IsFocusable = false;
    PRAGMA_ENABLE_DEPRECATION_WARNINGS
}

void ApplyTextAppearance(UTextBlock* TextBlock, int32 SizePx, bool bBold, const FLinearColor& Color)
{
    if (!TextBlock)
    {
        return;
    }
    TextBlock->SetFont(MakeInterfaceFontInfo(SizePx, bBold));
    TextBlock->SetColorAndOpacity(FSlateColor(Color));
}

UCanvasPanelSlot* AddWidgetToCanvas(UCanvasPanel* Canvas, UWidget* Child, const FVector2D& Position,
                                    const FVector2D& Size)
{
    if (!Canvas || !Child)
    {
        return nullptr;
    }
    UCanvasPanelSlot* CanvasSlot = Canvas->AddChildToCanvas(Child);
    if (CanvasSlot)
    {
        CanvasSlot->SetAnchors(FAnchors(0.0f, 0.0f, 0.0f, 0.0f));
        CanvasSlot->SetAlignment(FVector2D(0.0f, 0.0f));
        CanvasSlot->SetPosition(Position);
        CanvasSlot->SetSize(Size);
    }
    return CanvasSlot;
}

UCanvasPanelSlot* AddAnchoredWidgetToCanvas(UCanvasPanel* Canvas, UWidget* Child, const FAnchoredPlacement& Placement)
{
    if (!Canvas || !Child)
    {
        return nullptr;
    }
    UCanvasPanelSlot* CanvasSlot = Canvas->AddChildToCanvas(Child);
    if (CanvasSlot)
    {
        CanvasSlot->SetAnchors(Placement.Anchors);
        CanvasSlot->SetAlignment(Placement.Alignment);
        CanvasSlot->SetPosition(Placement.Position);
        CanvasSlot->SetSize(Placement.Size);
    }
    return CanvasSlot;
}

AMurimPlayerController* FindMurimPlayerController(const UUserWidget* Widget)
{
    if (!Widget)
    {
        return nullptr;
    }
    if (AMurimPlayerController* OwningPC = Cast<AMurimPlayerController>(Widget->GetOwningPlayer()))
    {
        return OwningPC;
    }
    const UWorld* World = Widget->GetWorld();
    return World ? Cast<AMurimPlayerController>(World->GetFirstPlayerController()) : nullptr;
}

void RegisterPointerBlocker(const UUserWidget* Widget, const IMurimPointerBlocker* Blocker)
{
    if (AMurimPlayerController* PC = FindMurimPlayerController(Widget))
    {
        PC->RegisterPointerBlocker(Blocker);
    }
}

void UnregisterPointerBlocker(const UUserWidget* Widget, const IMurimPointerBlocker* Blocker)
{
    if (AMurimPlayerController* PC = FindMurimPlayerController(Widget))
    {
        PC->UnregisterPointerBlocker(Blocker);
    }
}

FReply HandlePanelMouseButtonDown(const FPointerEvent& MouseEvent)
{
    const FKey Button = MouseEvent.GetEffectingButton();
    if (Button == EKeys::MiddleMouseButton || Button == EKeys::LeftMouseButton || Button == EKeys::RightMouseButton)
    {
        return FReply::Handled();
    }
    return FReply::Unhandled();
}

#if !UE_BUILD_SHIPPING
FIntPoint ResolveViewportSizeOrDefault(const UUserWidget* Widget)
{
    if (Widget && Widget->GetWorld())
    {
        if (UGameViewportClient* Viewport = Widget->GetWorld()->GetGameViewport())
        {
            FVector2D ViewportSizeF = FVector2D::ZeroVector;
            Viewport->GetViewportSize(ViewportSizeF);
            const FIntPoint SizeInt(FMath::RoundToInt32(ViewportSizeF.X), FMath::RoundToInt32(ViewportSizeF.Y));
            if (SizeInt.X > 0 && SizeInt.Y > 0)
            {
                return SizeInt;
            }
        }
    }
    return FIntPoint(1920, 1080);
}

FBox2D ComputeWidgetViewportBounds(const UUserWidget* RootWidget, const UWidget* PanelWidget,
                                   const FIntPoint& ViewportSize, float FallbackWidth1080, float FallbackHeight1080,
                                   float FallbackTopY1080)
{
    const float ViewW = (ViewportSize.X > 0) ? static_cast<float>(ViewportSize.X) : 1920.0f;
    const float ViewH = (ViewportSize.Y > 0) ? static_cast<float>(ViewportSize.Y) : 1080.0f;

    if (RootWidget && PanelWidget)
    {
        const FGeometry& RootGeom = RootWidget->GetCachedGeometry();
        const FGeometry& PanelGeom = PanelWidget->GetCachedGeometry();
        if (RootGeom.GetLocalSize().X > 1.0f && RootGeom.GetLocalSize().Y > 1.0f &&
            PanelGeom.GetLocalSize().X > 1.0f && PanelGeom.GetLocalSize().Y > 1.0f)
        {
            const FSlateRect RootRect = RootGeom.GetLayoutBoundingRect();
            const FSlateRect PanelRect = PanelGeom.GetLayoutBoundingRect();
            const FVector2D RootSize = RootRect.GetSize();
            if (RootSize.X > 1.0f && RootSize.Y > 1.0f)
            {
                const float ScaleX = ViewW / RootSize.X;
                const float ScaleY = ViewH / RootSize.Y;
                const FVector2D Min((PanelRect.Left - RootRect.Left) * ScaleX,
                                    (PanelRect.Top - RootRect.Top) * ScaleY);
                const FVector2D Max((PanelRect.Right - RootRect.Left) * ScaleX,
                                    (PanelRect.Bottom - RootRect.Top) * ScaleY);
                return FBox2D(Min, Max);
            }
        }
    }

    const float DpiScale = ViewH / 1080.0f;
    const float Width = FallbackWidth1080 * DpiScale;
    const float Height = FallbackHeight1080 * DpiScale;
    const float Left = (ViewW - Width) * 0.5f;
    const float Top = FallbackTopY1080 * DpiScale;
    return FBox2D(FVector2D(Left, Top), FVector2D(Left + Width, Top + Height));
}

bool IsViewportPosInsidePanel(const UUserWidget* RootWidget, const UWidget* PanelWidget, const FVector2D& ViewportPos,
                              const FIntPoint& ViewportSize, float FallbackWidth1080, float FallbackHeight1080,
                              float FallbackTopY1080)
{
    if (!RootWidget || !RootWidget->IsInViewport() || !RootWidget->IsVisible())
    {
        return false;
    }
    const FBox2D Bounds = ComputeWidgetViewportBounds(RootWidget, PanelWidget, ViewportSize, FallbackWidth1080,
                                                      FallbackHeight1080, FallbackTopY1080);
    return Bounds.bIsValid && ViewportPos.X >= Bounds.Min.X && ViewportPos.X <= Bounds.Max.X &&
           ViewportPos.Y >= Bounds.Min.Y && ViewportPos.Y <= Bounds.Max.Y;
}
#endif
} // namespace MurimUI
