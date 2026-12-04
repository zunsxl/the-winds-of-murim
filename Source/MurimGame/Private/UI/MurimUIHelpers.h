#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Input/Reply.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"

class AMurimPlayerController;
class IMurimPointerBlocker;
class UButton;
class UCanvasPanel;
class UCanvasPanelSlot;
class UFont;
class UTextBlock;
class UTexture2D;
class UUserWidget;
class UWidget;
struct FPointerEvent;

#include "Widgets/Layout/Anchors.h"

namespace MurimUI
{
struct FAnchoredPlacement
{
    FAnchors Anchors;
    FVector2D Alignment = FVector2D::ZeroVector;
    FVector2D Position = FVector2D::ZeroVector;
    FVector2D Size = FVector2D::ZeroVector;
};

inline constexpr float ReferenceScalePtPerPx = 0.75f;
inline const TCHAR* SeparatorGlyph = TEXT("\u00B7");

FLinearColor GetPaperToneColor();
FLinearColor GetVeilColor();
FLinearColor GetInkColor();

UTexture2D* LoadOptionalTexture(const TCHAR* AssetPath);
UFont* LoadInterfaceFont();
FSlateFontInfo MakeInterfaceFontInfo(int32 SizePx, bool bBold);

FSlateBrush MakeSolidColorBrush(const FLinearColor& Color);
FSlateBrush MakeNineSliceBrush(UTexture2D* Texture, float NormalizedMargin, const FLinearColor& FallbackColor);
FSlateBrush MakeImageBrush(UTexture2D* Texture, const FVector2D& ImageSize, const FLinearColor& FallbackColor);

FButtonStyle MakeZeroSoundButtonStyle(const FSlateBrush& NormalBrush, const FSlateBrush& HoverBrush,
                                      const FSlateBrush& PressedBrush);
void ConfigureNonFocusableButton(UButton* Button, const FButtonStyle& Style);
void ApplyTextAppearance(UTextBlock* TextBlock, int32 SizePx, bool bBold, const FLinearColor& Color);

UCanvasPanelSlot* AddWidgetToCanvas(UCanvasPanel* Canvas, UWidget* Child, const FVector2D& Position,
                                    const FVector2D& Size);
UCanvasPanelSlot* AddAnchoredWidgetToCanvas(UCanvasPanel* Canvas, UWidget* Child, const FAnchoredPlacement& Placement);

AMurimPlayerController* FindMurimPlayerController(const UUserWidget* Widget);
void RegisterPointerBlocker(const UUserWidget* Widget, const IMurimPointerBlocker* Blocker);
void UnregisterPointerBlocker(const UUserWidget* Widget, const IMurimPointerBlocker* Blocker);
FReply HandlePanelMouseButtonDown(const FPointerEvent& MouseEvent);

#if !UE_BUILD_SHIPPING
FBox2D ComputeWidgetViewportBounds(const UUserWidget* RootWidget, const UWidget* PanelWidget,
                                   const FIntPoint& ViewportSize, float FallbackWidth1080, float FallbackHeight1080,
                                   float FallbackTopY1080);
bool IsViewportPosInsidePanel(const UUserWidget* RootWidget, const UWidget* PanelWidget, const FVector2D& ViewportPos,
                              const FIntPoint& ViewportSize, float FallbackWidth1080, float FallbackHeight1080,
                              float FallbackTopY1080);
FIntPoint ResolveViewportSizeOrDefault(const UUserWidget* Widget);
#endif
} // namespace MurimUI
