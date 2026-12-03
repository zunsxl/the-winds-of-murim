#pragma once

#include "Blueprint/UserWidget.h"
#include "CoreMinimal.h"
#include "MurimLoadingScreen.generated.h"

class UBorder;
class UCanvasPanel;
class UImage;

/**
 * Full-screen #F4EDDB loading veil with a centred 96x96 ink mark rotating at 180 deg/s (§3.9.1, ART-016).
 */
UCLASS()
class MURIMGAME_API UMurimLoadingScreen : public UUserWidget
{
    GENERATED_BODY()

public:
    static constexpr float LoadingMarkSize = 96.0f;
    static constexpr float RotationDegPerSec = 180.0f;

    virtual void NativeOnInitialized() override;
    virtual void NativeConstruct() override;
    virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
    virtual bool NativeSupportsKeyboardFocus() const override;

    virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
    virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

    float GetRotationAngleDeg() const
    {
        return RotationAngleDeg;
    }
    UImage* GetLoadingMarkImage() const
    {
        return LoadingMarkImage;
    }

protected:
    virtual TSharedRef<SWidget> RebuildWidget() override;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UCanvasPanel> RootCanvas;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UBorder> LoadingBackground;

    UPROPERTY(meta = (BindWidgetOptional))
    TObjectPtr<UImage> LoadingMarkImage;

private:
    void EnsureWidgetTreeBuilt();

    float RotationAngleDeg = 0.0f;
};
