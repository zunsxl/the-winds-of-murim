#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"
#include "Styling/SlateTypes.h"
#include "UI/MurimUITypes.h"
#include "UObject/Object.h"
#include "MurimUIStyleHelper.generated.h"

class UBorder;
class UButton;
class UImage;
class USizeBox;
class UTextBlock;
class UTexture2D;
class UFont;
class UWidgetTree;

/** Bundle of UMG child pointers for an ink-and-paper button with non-color state marker. */
USTRUCT()
struct MURIMGAME_API FMurimInkButtonRefs
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UBorder> OuterFrame = nullptr;

	UPROPERTY()
	TObjectPtr<UButton> Button = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> StateBadgeText = nullptr;

	UPROPERTY()
	TObjectPtr<UTextBlock> LabelText = nullptr;

	UPROPERTY()
	TObjectPtr<UImage> IconImage = nullptr;
};

/**
 * Loads UIThemeConfig.json and builds Dark Lacquer-Ink Slate brushes, fonts, and
 * ART-014 non-color interactive state styles with programmatic Slate fallbacks.
 */
UCLASS()
class MURIMGAME_API UMurimUIStyleHelper : public UObject
{
	GENERATED_BODY()

public:
	bool LoadThemeConfig(const FString& OverrideFullPath = FString());

	const FMurimUIThemeConfig& GetTheme() const { return Theme; }
	bool DidLoadFromDisk() const { return bLoadedFromDisk; }

	FMurimControlVisualSpec GetControlVisualSpec(EMurimControlState State) const;
	static bool IsStateApplicable(EMurimControlType ControlType, EMurimControlState State);

	UTexture2D* ResolveTexture(const FString& AssetPath);
	FSlateFontInfo BuildDisplayFontInfo(int32 PointSize) const;
	FSlateFontInfo BuildBodyFontInfo(int32 PointSize) const;

	FSlateBrush MakeNineSliceBrush(
		const FString& AssetPath,
		const FMargin& SliceMargin,
		const FLinearColor& FallbackFill,
		const FLinearColor& FallbackBorder,
		float BorderWidthPx = 1.0f);

	FSlateBrush MakeImageBrush(
		const FString& AssetPath,
		const FVector2D& SizePx,
		const FLinearColor& Tint = FLinearColor::White);

	FButtonStyle BuildInkButtonStyle(
		bool bSelected,
		bool bEnabled,
		bool bUsePrimaryFrame = false,
		bool bForceVisualState = false,
		EMurimControlState ForcedState = EMurimControlState::Idle);
	FCheckBoxStyle BuildCheckboxStyle();
	FComboBoxStyle BuildComboBoxStyle();
	FTableRowStyle BuildDropdownRowStyle();
	FSliderStyle BuildSliderStyle();

#if !UE_BUILD_SHIPPING
	FCheckBoxStyle BuildCheckboxStyleForState(EMurimControlState State);
	FComboBoxStyle BuildComboBoxStyleForState(EMurimControlState State);
	FSliderStyle BuildSliderStyleForState(EMurimControlState State);
#endif

	FMurimInkButtonRefs ConstructInkButton(
		UWidgetTree* Tree,
		FName BaseName,
		const FString& Label,
		int32 FontPt,
		bool bIncludeIcon = false);

	void ApplyInkButtonVisualState(
		const FMurimInkButtonRefs& Refs,
		EMurimControlState State,
		bool bUsePrimaryFrame = false,
		bool bForceVisualState = false);

	UTextBlock* ConstructStyledText(
		UWidgetTree* Tree,
		FName WidgetName,
		const FString& InitialText,
		int32 FontPt,
		bool bDisplayFont = false);

	USizeBox* ConstructDividerLine(
		UWidgetTree* Tree,
		FName WidgetName,
		float WidthPx = 420.0f,
		UImage** OutImage = nullptr);

	static void NotifyPointerOverHud(UWorld* World, bool bOverHud);

private:
	void PreloadThemeAssets();
	void EnsureDisplayFontLoaded();
	UFont* ResolveFontAsset(const FString& AssetPath);

	FMurimUIThemeConfig Theme;
	bool bLoadedFromDisk = false;
	bool bDisplayFontResolveAttempted = false;

	UPROPERTY(Transient)
	TMap<FString, TObjectPtr<UTexture2D>> CachedTextures;

	UPROPERTY(Transient)
	TObjectPtr<UFont> CachedDisplayFont = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UFont> CachedBodyFont = nullptr;
};
