#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "Player/MurimPointerBlocker.h"
#include "Styling/SlateBrush.h"
#include "MurimKeyReference.generated.h"

class UBorder;
class UCanvasPanel;
class UTextBlock;

/** Input icon style for each row of UMurimKeyReference (§3.8, ART-013). */
enum class EMurimKeyRefIconKind : uint8
{
    KeyCap = 0,
    ScreenEdge = 1,
    MiddleDrag = 2,
    Wheel = 3,
    LeftClick = 4
};

/** Single entry in the §3.8 key-reference table. */
struct MURIMGAME_API FMurimKeyRefRow
{
    FString Heading;
    FString InputLabel;
    FString Description;
    EMurimKeyRefIconKind IconKind = EMurimKeyRefIconKind::KeyCap;
};

#if !UE_BUILD_SHIPPING
/** Read-only snapshot of UMurimKeyReference layout, rows, and bounds for automated playtests (§3.4.3). */
struct MURIMGAME_API FMurimKeyRefSnapshot
{
    bool bVisible = false;
    int32 HeadingCount = 0;
    int32 RowCount = 0;
    bool bHasScrollBox = false;
    bool bSupportsKeyboardFocus = false;
    FBox2D SheetBounds = FBox2D(ForceInit);
    TArray<FString> Headings;
    TArray<FString> RowInputs;
    TArray<FString> RowDescriptions;
};
#endif

/**
 * Mid-screen key-reference sheet (§3.8, ART-013).
 * Does not pause the simulation, has no scroll box, and blocks wheel/MMB/edge-pan while hovered.
 */
UCLASS()
class MURIMGAME_API UMurimKeyReference : public UUserWidget, public IMurimPointerBlocker
{
    GENERATED_BODY()

public:
    static constexpr float SheetWidth = 960.0f;
    static constexpr float SheetHeight = 720.0f;
    static constexpr float SheetTopY = 200.0f;
    static constexpr float PaddingX = 36.0f;
    static constexpr float PaddingY = 28.0f;
    static constexpr float HeadingHeight = 34.0f;
    static constexpr float RowHeight = 32.0f;
    static constexpr float SectionGap = 12.0f;

    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual bool NativeSupportsKeyboardFocus() const override;

    virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual void NativeOnMouseEnter(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual void NativeOnMouseLeave(const FPointerEvent& InMouseEvent) override;

    virtual bool IsPointerOverPanel() const override;

#if !UE_BUILD_SHIPPING
    virtual bool ContainsViewportPosition(const FVector2D& ViewportPos, const FIntPoint& ViewportSize) const override;
    FMurimKeyRefSnapshot GetKeyRefSnapshot() const;
#endif

    /** Authoritative headings and rows in §3.8 order. */
    static const TArray<FString>& GetHeadings();
    static const TArray<FMurimKeyRefRow>& GetRows();

    /** Inspection accessors for layout and text verification (T-ENG-13). */
    UWidget* GetSheetContainer() const;
    UCanvasPanel* GetContentCanvas() const;
    TArray<UTextBlock*> GetBuiltHeadingBlocks() const;
    TArray<UTextBlock*> GetBuiltInputLabelBlocks() const;
    TArray<UTextBlock*> GetBuiltDescriptionBlocks() const;
    TArray<UTextBlock*> GetAllTextBlocks() const;

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> RootCanvas;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> SheetPanel;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UBorder> SheetBackground;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> ContentCanvas;

private:
    void EnsureResourcesLoaded();
    void EnsureWidgetTreeBuilt();
    void BuildFallbackContainer();
    void ConfigureContainerWidgets();
    void BuildSectionRows();
    void AddHeadingWidget(const FString& HeadingText, float PosY, int32 Index);
    void AddRowWidget(const FMurimKeyRefRow& Row, float PosY, int32 Index);
    UWidget* BuildInputIndicator(const FMurimKeyRefRow& Row, int32 Index);
    FSlateBrush GetPictogramBrush(EMurimKeyRefIconKind Kind) const;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UTextBlock>> BuiltHeadingBlocks;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UTextBlock>> BuiltInputLabelBlocks;

    UPROPERTY(Transient)
    TArray<TObjectPtr<UTextBlock>> BuiltDescriptionBlocks;

    UPROPERTY(Transient)
    FSlateBrush KeyCapBrush;

    UPROPERTY(Transient)
    FSlateBrush PictoWheelBrush;

    UPROPERTY(Transient)
    FSlateBrush PictoMiddleDragBrush;

    UPROPERTY(Transient)
    FSlateBrush PictoLeftClickBrush;

    UPROPERTY(Transient)
    FSlateBrush PictoScreenEdgeBrush;

    bool bResourcesLoaded = false;
    bool bPointerOverPanel = false;
};
