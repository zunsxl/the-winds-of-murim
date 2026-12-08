#pragma once

#include "CoreMinimal.h"
#include "UI/MurimBaseWidget.h"
#include "UI/MurimUIStyleHelper.h"
#include "MurimPauseMenuWidget.generated.h"

class UBorder;
class UImage;
class UTextBlock;

/**
 * Esc Pause / System Menu modal (ART-013) presenting Resume, Settings & Controls,
 * immediate Return to Title, and Quit over a dimmed backdrop.
 */
UCLASS()
class MURIMGAME_API UMurimPauseMenuWidget : public UMurimBaseWidget
{
	GENERATED_BODY()

public:
	UMurimPauseMenuWidget(const FObjectInitializer& ObjectInitializer);

	UFUNCTION()
	void ClickResume();

	UFUNCTION()
	void ClickSettings();

	UFUNCTION()
	void ClickReturnToTitle();

	UFUNCTION()
	void ClickQuit();

	UButton* GetResumeButton() const { return ResumeBtn.Button; }
	UButton* GetSettingsButton() const { return SettingsBtn.Button; }
	UButton* GetReturnToTitleButton() const { return ReturnToTitleBtn.Button; }
	UButton* GetQuitButton() const { return QuitBtn.Button; }

protected:
	virtual void BuildWidgetTree() override;
	virtual void ApplyThemeStyles() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

private:
	UPROPERTY()
	TObjectPtr<UBorder> DimBackdrop = nullptr;

	UPROPERTY()
	TObjectPtr<UBorder> ModalFrameBorder = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> HeaderText = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> DividerImage = nullptr;

	UPROPERTY()
	FMurimInkButtonRefs ResumeBtn;

	UPROPERTY()
	FMurimInkButtonRefs SettingsBtn;

	UPROPERTY()
	FMurimInkButtonRefs ReturnToTitleBtn;

	UPROPERTY()
	FMurimInkButtonRefs QuitBtn;
};
