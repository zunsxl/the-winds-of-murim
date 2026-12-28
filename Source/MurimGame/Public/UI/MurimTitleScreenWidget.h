#pragma once

#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimTitleScreenWidget.generated.h"

class UBorder;
class UImage;
class USizeBox;
class UTextBlock;
class UVerticalBox;

/**
 * Ink-and-paper Title Screen overlay (ART-011) presenting Start, Settings, and Quit
 * over the live drifting home valley while leaving >= 65% of the valley visible.
 */
UCLASS()
class MURIMGAME_API UMurimTitleScreenWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimTitleScreenWidget(const FObjectInitializer& ObjectInitializer);

	UFUNCTION()
	void ClickStart();

	UFUNCTION()
	void ClickSettings();

	UFUNCTION()
	void ClickQuit();

	UButton* GetStartButton() const { return StartBtn.Button; }
	UButton* GetSettingsButton() const { return SettingsBtn.Button; }
	UButton* GetQuitButton() const { return QuitBtn.Button; }
	const FMurimInkButtonRefs& GetStartButtonRefs() const { return StartBtn; }
	const FMurimInkButtonRefs& GetSettingsButtonRefs() const { return SettingsBtn; }
	USizeBox* GetDividerSizeBox() const { return DividerSizer; }
	FString GetWordmarkTitleText() const;

	/** Opaque launch cover over the title and the city while the first drawing pipelines compile. */
	void SetLoadingCover(bool bShown, bool bShowColdMessage = true);

	float GetOverlayCoverageFraction() const { return 0.18f; }

#if !UE_BUILD_SHIPPING
	void SetPlaytestActionPreviewState(EMurimControlState State);
#endif

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	void BuildTitleButtons(UMurimUIStyleHelper* Helper, UVerticalBox* Stack);
	void ApplyWordmarkStyles(UMurimUIStyleHelper* Helper, const FMurimUIThemeConfig& Theme);

	UPROPERTY()
	TObjectPtr<UBorder> LoadingCover = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> LoadingCoverText = nullptr;

	UFUNCTION()
	void HandleStartClicked();

	UFUNCTION()
	void HandleSettingsClicked();

	UFUNCTION()
	void HandleQuitClicked();

	UPROPERTY()
	TObjectPtr<UBorder> TitlePanelBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UVerticalBox> WordmarkContainer = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> WordmarkImage = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> WordmarkFallbackText = nullptr;

	UPROPERTY()
	TObjectPtr<USizeBox> DividerSizer = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> DividerImage = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs StartBtn;

	UPROPERTY()
	FMurimInkButtonRefs SettingsBtn;

	UPROPERTY()
	FMurimInkButtonRefs QuitBtn;
};
