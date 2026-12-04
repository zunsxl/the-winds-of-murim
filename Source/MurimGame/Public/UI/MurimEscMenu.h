#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "Styling/SlateTypes.h"
#include "MurimEscMenu.generated.h"

class UBorder;
class UButton;
class UCanvasPanel;
class UTextBlock;

DECLARE_MULTICAST_DELEGATE(FOnMurimEscMenuAction);

#if !UE_BUILD_SHIPPING
/** Read-only snapshot of UMurimEscMenu state and bounds for automated playtests (§3.4.3). */
struct MURIMGAME_API FMurimEscMenuSnapshot
{
    bool bVisible = false;
    bool bVeilVisible = false;
    float VeilAlpha = 0.0f;
    int32 ButtonCount = 0;
    bool bResumeButtonValid = false;
    bool bQuitButtonValid = false;
    bool bSupportsKeyboardFocus = false;
    bool bAnyButtonFocusable = false;
    FBox2D MenuSheetBounds = FBox2D(ForceInit);
};
#endif

/**
 * Full-screen 50% paper-tone veil and centred 360x240 Esc menu with Resume and Quit (§3.9.2, ART-014).
 * Consumes pointer clicks/wheel on the veil and disables keyboard focus on both buttons.
 */
UCLASS()
class MURIMGAME_API UMurimEscMenu : public UUserWidget
{
    GENERATED_BODY()

public:
    static constexpr float SheetWidth = 360.0f;
    static constexpr float SheetHeight = 240.0f;
    static constexpr float ButtonWidth = 240.0f;
    static constexpr float ButtonHeight = 56.0f;

    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeDestruct() override;
    virtual bool NativeSupportsKeyboardFocus() const override;

    virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

    FOnMurimEscMenuAction OnResumeRequested;
    FOnMurimEscMenuAction OnQuitRequested;

    UFUNCTION()
    void HandleResumeClicked();

    UFUNCTION()
    void HandleQuitClicked();

    /** Inspection accessors for tests (T-ENG-10, T-ENG-12, T-ENG-13). */
    UWidget* GetVeilWidget() const;
    UWidget* GetMenuSheetWidget() const;
    UButton* GetResumeButton() const;
    UButton* GetQuitButton() const;
    TArray<UButton*> GetMenuButtons() const;
    TArray<UTextBlock*> GetAllTextBlocks() const;

#if !UE_BUILD_SHIPPING
    FMurimEscMenuSnapshot GetEscMenuSnapshot() const;
#endif

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> RootCanvas;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UBorder> VeilBackground;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> MenuSheetPanel;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UBorder> MenuSheetBackground;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> ResumeButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> ResumeButtonText;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UButton> QuitButton;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UTextBlock> QuitButtonText;

private:
    void EnsureResourcesLoaded();
    void EnsureWidgetTreeBuilt();
    void CreateMenuButton(const TCHAR* Name, const TCHAR* Label, float PosY, TObjectPtr<UButton>& OutButton,
                          TObjectPtr<UTextBlock>& OutLabel);
    void ConfigureExistingButtons();
    void BindButtonClicks();
    void UnbindButtonClicks();

    UPROPERTY(Transient)
    FButtonStyle MenuButtonStyle;
    bool bResourcesLoaded = false;
    bool bButtonsBound = false;
};
