#include "UI/MurimUIStyleHelper.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimPlayerController.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Styling/SlateBrush.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Engine/Font.h"
#include "Engine/FontFace.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Styling/CoreStyle.h"

namespace
{
	bool ParseHexNibble(TCHAR Ch, uint8& OutVal)
	{
		if (Ch >= TEXT('0') && Ch <= TEXT('9'))
		{
			OutVal = static_cast<uint8>(Ch - TEXT('0'));
			return true;
		}
		if (Ch >= TEXT('a') && Ch <= TEXT('f'))
		{
			OutVal = static_cast<uint8>(10 + (Ch - TEXT('a')));
			return true;
		}
		if (Ch >= TEXT('A') && Ch <= TEXT('F'))
		{
			OutVal = static_cast<uint8>(10 + (Ch - TEXT('A')));
			return true;
		}
		return false;
	}

	bool ParseHexByte(const FString& Hex, int32 Offset, uint8& OutByte)
	{
		uint8 Hi = 0;
		uint8 Lo = 0;
		if (!ParseHexNibble(Hex[Offset], Hi) || !ParseHexNibble(Hex[Offset + 1], Lo))
		{
			return false;
		}
		OutByte = static_cast<uint8>((Hi << 4) | Lo);
		return true;
	}

	bool TryParseHexColor(const FString& Hex, float Alpha, FLinearColor& OutColor)
	{
		if (Hex.Len() != 7 || Hex[0] != TEXT('#'))
		{
			return false;
		}
		uint8 R = 0;
		uint8 G = 0;
		uint8 B = 0;
		if (!ParseHexByte(Hex, 1, R) || !ParseHexByte(Hex, 3, G) || !ParseHexByte(Hex, 5, B))
		{
			return false;
		}
		OutColor = FLinearColor::FromSRGBColor(FColor(R, G, B, 255));
		OutColor.A = FMath::Clamp(Alpha, 0.0f, 1.0f);
		return true;
	}

	bool ReadHexField(const FJsonObject& Obj, const TCHAR* Key, float Alpha, FLinearColor& OutColor)
	{
		FString HexStr;
		if (!Obj.TryGetStringField(Key, HexStr))
		{
			return false;
		}
		return TryParseHexColor(HexStr, Alpha, OutColor);
	}

	bool ReadAssetPathField(const FJsonObject& Obj, const TCHAR* Key, FString& OutPath)
	{
		FString Candidate;
		if (!Obj.TryGetStringField(Key, Candidate) || !Candidate.StartsWith(TEXT("/Game/")))
		{
			return false;
		}
		OutPath = Candidate;
		return true;
	}

	bool ReadMarginField(const FJsonObject& Obj, const TCHAR* Key, FMargin& OutMargin)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Obj.TryGetArrayField(Key, Arr) || !Arr || Arr->Num() != 4)
		{
			return false;
		}
		float Values[4] = {0.0f, 0.0f, 0.0f, 0.0f};
		for (int32 Idx = 0; Idx < 4; ++Idx)
		{
			double Raw = 0.0;
			if (!(*Arr)[Idx].IsValid() || !(*Arr)[Idx]->TryGetNumber(Raw) || !FMath::IsFinite(Raw) || Raw < 0.0 || Raw > 0.5)
			{
				return false;
			}
			Values[Idx] = static_cast<float>(Raw);
		}
		OutMargin = FMargin(Values[0], Values[1], Values[2], Values[3]);
		return true;
	}

	bool ReadVec2Field(const FJsonObject& Obj, const TCHAR* Key, FVector2D& OutVec)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Obj.TryGetArrayField(Key, Arr) || !Arr || Arr->Num() != 2)
		{
			return false;
		}
		double X = 0.0;
		double Y = 0.0;
		if (!(*Arr)[0].IsValid() || !(*Arr)[0]->TryGetNumber(X) || !FMath::IsFinite(X)
			|| !(*Arr)[1].IsValid() || !(*Arr)[1]->TryGetNumber(Y) || !FMath::IsFinite(Y))
		{
			return false;
		}
		OutVec = FVector2D(X, Y);
		return true;
	}

	bool ReadFontSizeField(const FJsonObject& Obj, const TCHAR* Key, int32& OutSize)
	{
		double Raw = 0.0;
		if (!Obj.TryGetNumberField(Key, Raw) || !FMath::IsFinite(Raw) || Raw < 8.0 || Raw > 96.0)
		{
			return false;
		}
		OutSize = static_cast<int32>(FMath::RoundToInt(Raw));
		return true;
	}

	bool ParseThemePalette(const FJsonObject& Root, FMurimUIThemeConfig& OutTheme)
	{
		const TSharedPtr<FJsonObject>* Pal = nullptr;
		if (!Root.TryGetObjectField(TEXT("palette"), Pal) || !Pal || !Pal->IsValid())
		{
			return false;
		}
		bool bOk = ReadHexField(**Pal, TEXT("panelSlateHex"), 0.92f, OutTheme.PanelSlate);
		bOk &= ReadHexField(**Pal, TEXT("hoverSlateHex"), 0.96f, OutTheme.HoverSlate);
		bOk &= ReadHexField(**Pal, TEXT("pressedInkHex"), 0.98f, OutTheme.PressedInk);
		bOk &= ReadHexField(**Pal, TEXT("warmIvoryTextHex"), 1.0f, OutTheme.WarmIvoryText);
		bOk &= ReadHexField(**Pal, TEXT("brightIvoryHighlightHex"), 1.0f, OutTheme.BrightIvoryHighlight);
		bOk &= ReadHexField(**Pal, TEXT("bronzeGoldHex"), 1.0f, OutTheme.BronzeGold);
		bOk &= ReadHexField(**Pal, TEXT("bronzeGoldHighlightHex"), 1.0f, OutTheme.BronzeGoldHighlight);
		bOk &= ReadHexField(**Pal, TEXT("bronzeGoldShadowHex"), 1.0f, OutTheme.BronzeGoldShadow);
		bOk &= ReadHexField(**Pal, TEXT("cinnabarSealHex"), 1.0f, OutTheme.CinnabarSeal);
		bOk &= ReadHexField(**Pal, TEXT("cinnabarBrightRimHex"), 1.0f, OutTheme.CinnabarBrightRim);
		bOk &= ReadHexField(**Pal, TEXT("disabledMutedSlateHex"), 0.75f, OutTheme.DisabledMutedSlate);
		return bOk;
	}

	bool ParseThemeTypographyAndMargins(const FJsonObject& Root, FMurimUIThemeConfig& OutTheme)
	{
		const TSharedPtr<FJsonObject>* Typo = nullptr;
		const TSharedPtr<FJsonObject>* Margins = nullptr;
		const TSharedPtr<FJsonObject>* Pivots = nullptr;
		if (!Root.TryGetObjectField(TEXT("typography"), Typo) || !Typo || !Typo->IsValid()
			|| !Root.TryGetObjectField(TEXT("margins"), Margins) || !Margins || !Margins->IsValid()
			|| !Root.TryGetObjectField(TEXT("pivotsAndHotspots"), Pivots) || !Pivots || !Pivots->IsValid())
		{
			return false;
		}

		bool bOk = ReadAssetPathField(**Typo, TEXT("displayFontPath"), OutTheme.DisplayFontPath);
		bOk &= ReadAssetPathField(**Typo, TEXT("bodyFontPath"), OutTheme.BodyFontPath);
		bOk &= ReadFontSizeField(**Typo, TEXT("displayTitlePt"), OutTheme.DisplayTitlePt);
		bOk &= ReadFontSizeField(**Typo, TEXT("displayModalHeaderPt"), OutTheme.DisplayModalHeaderPt);
		bOk &= ReadFontSizeField(**Typo, TEXT("bodyHudPt"), OutTheme.BodyHudPt);
		bOk &= ReadFontSizeField(**Typo, TEXT("bodySmallPt"), OutTheme.BodySmallPt);

		bOk &= ReadMarginField(**Margins, TEXT("titlePanel"), OutTheme.TitlePanelMargin);
		bOk &= ReadMarginField(**Margins, TEXT("modalFrame"), OutTheme.ModalFrameMargin);
		bOk &= ReadMarginField(**Margins, TEXT("primaryBtn"), OutTheme.PrimaryBtnMargin);
		bOk &= ReadMarginField(**Margins, TEXT("hudBar"), OutTheme.HudBarMargin);
		bOk &= ReadMarginField(**Margins, TEXT("stateFrame"), OutTheme.StateFrameMargin);
		bOk &= ReadMarginField(**Margins, TEXT("keycapBadge"), OutTheme.KeycapBadgeMargin);
		bOk &= ReadMarginField(**Margins, TEXT("sliderTrack"), OutTheme.SliderTrackMargin);
		bOk &= ReadMarginField(**Margins, TEXT("interactPrompt"), OutTheme.InteractPromptMargin);

		bOk &= ReadVec2Field(**Pivots, TEXT("sunMoonDialPivot"), OutTheme.SunMoonDialPivot);
		bOk &= ReadVec2Field(**Pivots, TEXT("cursorDefaultHotspot"), OutTheme.CursorDefaultHotspot);
		bOk &= ReadVec2Field(**Pivots, TEXT("cursorSizePx"), OutTheme.CursorSizePx);
		return bOk;
	}

	bool ParseThemeTextures(const FJsonObject& Root, FMurimUIThemeConfig& OutTheme)
	{
		const TSharedPtr<FJsonObject>* Tex = nullptr;
		if (!Root.TryGetObjectField(TEXT("textures"), Tex) || !Tex || !Tex->IsValid())
		{
			return false;
		}
		const TPair<const TCHAR*, FString*> Fields[] = {
			{TEXT("titleWordmarkPath"), &OutTheme.TitleWordmarkPath},
			{TEXT("titlePanelPath"), &OutTheme.TitlePanelPath},
			{TEXT("primaryButtonFramePath"), &OutTheme.PrimaryButtonFramePath},
			{TEXT("hudBarFramePath"), &OutTheme.HudBarFramePath},
			{TEXT("sunMoonDialBgPath"), &OutTheme.SunMoonDialBgPath},
			{TEXT("sunMoonDialNeedlePath"), &OutTheme.SunMoonDialNeedlePath},
			{TEXT("seasonSpringIconPath"), &OutTheme.SeasonSpringIconPath},
			{TEXT("seasonSummerIconPath"), &OutTheme.SeasonSummerIconPath},
			{TEXT("seasonAutumnIconPath"), &OutTheme.SeasonAutumnIconPath},
			{TEXT("seasonWinterIconPath"), &OutTheme.SeasonWinterIconPath},
			{TEXT("weatherClearIconPath"), &OutTheme.WeatherClearIconPath},
			{TEXT("weatherMistIconPath"), &OutTheme.WeatherMistIconPath},
			{TEXT("weatherRainIconPath"), &OutTheme.WeatherRainIconPath},
			{TEXT("weatherSnowIconPath"), &OutTheme.WeatherSnowIconPath},
			{TEXT("reticleIdlePath"), &OutTheme.ReticleIdlePath},
			{TEXT("reticleTargetPath"), &OutTheme.ReticleTargetPath},
			{TEXT("interactPromptFramePath"), &OutTheme.InteractPromptFramePath},
			{TEXT("passTimeDialPath"), &OutTheme.PassTimeDialPath},
			{TEXT("compassRibbonFramePath"), &OutTheme.CompassRibbonFramePath},
			{TEXT("compassTicksPath"), &OutTheme.CompassTicksPath},
			{TEXT("compassCenterMarkPath"), &OutTheme.CompassCenterMarkPath},
			{TEXT("modalFramePath"), &OutTheme.ModalFramePath},
			{TEXT("dividerLinePath"), &OutTheme.DividerLinePath},
			{TEXT("keycapBadgePath"), &OutTheme.KeycapBadgePath},
			{TEXT("cursorDefaultPath"), &OutTheme.CursorDefaultPath},
			{TEXT("stateIdlePath"), &OutTheme.StateIdlePath},
			{TEXT("stateHoverPath"), &OutTheme.StateHoverPath},
			{TEXT("statePressedPath"), &OutTheme.StatePressedPath},
			{TEXT("stateSelectedPath"), &OutTheme.StateSelectedPath},
			{TEXT("stateDisabledPath"), &OutTheme.StateDisabledPath},
			{TEXT("checkboxOffPath"), &OutTheme.CheckboxOffPath},
			{TEXT("checkboxOnPath"), &OutTheme.CheckboxOnPath},
			{TEXT("dropdownArrowPath"), &OutTheme.DropdownArrowPath},
			{TEXT("sliderTrackPath"), &OutTheme.SliderTrackPath},
			{TEXT("sliderThumbPath"), &OutTheme.SliderThumbPath}
		};
		for (const auto& Pair : Fields)
		{
			if (!ReadAssetPathField(**Tex, Pair.Key, *Pair.Value))
			{
				return false;
			}
		}
		return true;
	}

	void ReadOptionalLabelsGroup(const FJsonObject& Root, const TCHAR* GroupKey,
		const TPair<const TCHAR*, FString*> Pairs[], int32 NumPairs)
	{
		const TSharedPtr<FJsonObject>* Group = nullptr;
		if (!Root.TryGetObjectField(GroupKey, Group) || !Group || !Group->IsValid())
		{
			return;
		}
		for (int32 Idx = 0; Idx < NumPairs; ++Idx)
		{
			FString Val;
			if ((*Group)->TryGetStringField(Pairs[Idx].Key, Val) && !Val.TrimStartAndEnd().IsEmpty())
			{
				*Pairs[Idx].Value = Val;
			}
		}
	}

	void ParseThemeOptionalLabels(const FJsonObject& Root, FMurimUIThemeConfig& OutTheme)
	{
		const TPair<const TCHAR*, FString*> GraphicsPairs[] = {
			{TEXT("tabLabel"), &OutTheme.GraphicsTabLabel},
			{TEXT("qualityPresetLabel"), &OutTheme.QualityPresetLabel},
			{TEXT("upscalerModeLabel"), &OutTheme.UpscalerModeLabel},
			{TEXT("renderScaleLabel"), &OutTheme.RenderScaleLabel},
			{TEXT("sharpnessLabel"), &OutTheme.SharpnessLabel}
		};
		ReadOptionalLabelsGroup(Root, TEXT("graphicsTab"), GraphicsPairs, UE_ARRAY_COUNT(GraphicsPairs));

		const TPair<const TCHAR*, FString*> CameraPairs[] = {
			{TEXT("tabLabel"), &OutTheme.CameraTabLabel},
			{TEXT("sensitivityLabel"), &OutTheme.MouseSensitivityLabel},
			{TEXT("invertLookYLabel"), &OutTheme.InvertLookYLabel},
			{TEXT("baseFlightSpeedLabel"), &OutTheme.BaseFlightSpeedLabel}
		};
		ReadOptionalLabelsGroup(Root, TEXT("cameraSettingsLabels"), CameraPairs, UE_ARRAY_COUNT(CameraPairs));

		const TSharedPtr<FJsonObject>* PassObj = nullptr;
		if (Root.TryGetObjectField(TEXT("passTimeModal"), PassObj) && PassObj && PassObj->IsValid())
		{
			FString TitleVal;
			if ((*PassObj)->TryGetStringField(TEXT("titleLabel"), TitleVal) && !TitleVal.TrimStartAndEnd().IsEmpty())
			{
				OutTheme.PassTimeTitleLabel = TitleVal;
			}
			double FadeOutRaw = 0.0;
			if ((*PassObj)->TryGetNumberField(TEXT("fadeOutSec"), FadeOutRaw) && FMath::IsFinite(FadeOutRaw) && FadeOutRaw > 0.0)
			{
				OutTheme.PassTimeFadeOutSec = static_cast<float>(FMath::Clamp(FadeOutRaw, 0.05, 2.0));
			}
			double FadeInRaw = 0.0;
			if ((*PassObj)->TryGetNumberField(TEXT("fadeInSec"), FadeInRaw) && FMath::IsFinite(FadeInRaw) && FadeInRaw > 0.0)
			{
				OutTheme.PassTimeFadeInSec = static_cast<float>(FMath::Clamp(FadeInRaw, 0.05, 2.0));
			}
		}
	}

	bool HasValidFontFaceData(const UFontFace* FaceAsset)
	{
		if (!FaceAsset)
		{
			return false;
		}
		if (FaceAsset->GetFontFaceData()->HasData())
		{
			return true;
		}
		return !FaceAsset->SourceFilename.IsEmpty() && FPaths::FileExists(FaceAsset->SourceFilename);
	}

	bool HasValidCompositeFont(const UFont* FontAsset)
	{
		if (!FontAsset)
		{
			return false;
		}
		const FCompositeFont* Composite = FontAsset->GetCompositeFont();
		if (!Composite)
		{
			return false;
		}
		for (const FTypefaceEntry& Entry : Composite->DefaultTypeface.Fonts)
		{
			if (!Entry.Font.HasFont())
			{
				continue;
			}
			if (const UFontFace* EntryFace = Cast<UFontFace>(Entry.Font.GetFontFaceAsset()))
			{
				if (HasValidFontFaceData(EntryFace))
				{
					return true;
				}
				continue;
			}
			const FFontFaceDataConstPtr FaceData = Entry.Font.GetFontFaceData();
			if (FaceData.IsValid() && FaceData->HasData())
			{
				return true;
			}
			const FString& FontFilename = Entry.Font.GetFontFilename();
			if (!FontFilename.IsEmpty() && FPaths::FileExists(FontFilename))
			{
				return true;
			}
		}
		return false;
	}
}

bool UMurimUIStyleHelper::LoadThemeConfig(const FString& OverrideFullPath)
{
	Theme = FMurimUIThemeConfig{};
	bLoadedFromDisk = false;

	const FString TargetPath = OverrideFullPath.IsEmpty()
		? UMurimConfigFileLoader::ResolveDataFilePath(MurimDataFiles::UiThemeConfig)
		: OverrideFullPath;

	TSharedPtr<FJsonObject> Root;
	FString Warning;
	if (!UMurimConfigFileLoader::LoadBoundedJsonFromDisk(TargetPath, MurimDataFiles::UiThemeConfig, Root, Warning))
	{
		UE_LOG(LogMurimGame, Warning, TEXT("UIThemeConfig.json fallback (%s); using compiled Dark Lacquer-Ink defaults."), *Warning);
		PreloadThemeAssets();
		return false;
	}

	double SchemaRaw = 0.0;
	if (!Root->TryGetNumberField(TEXT("schemaVersion"), SchemaRaw) || !FMath::IsFinite(SchemaRaw) || FMath::RoundToInt(SchemaRaw) != 1)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("UIThemeConfig.json invalid schemaVersion; using compiled defaults."));
		PreloadThemeAssets();
		return false;
	}

	FMurimUIThemeConfig Parsed;
	const bool bValid = ParseThemePalette(*Root, Parsed)
		&& ParseThemeTypographyAndMargins(*Root, Parsed)
		&& ParseThemeTextures(*Root, Parsed);
	if (!bValid)
	{
		UE_LOG(LogMurimGame, Warning, TEXT("UIThemeConfig.json failed field validation; using compiled defaults."));
		PreloadThemeAssets();
		return false;
	}
	ParseThemeOptionalLabels(*Root, Parsed);

	Theme = Parsed;
	bLoadedFromDisk = true;
	PreloadThemeAssets();
	return true;
}

void UMurimUIStyleHelper::PreloadThemeAssets()
{
	CachedTextures.Reset();
	CachedDisplayFont = ResolveFontAsset(Theme.DisplayFontPath);
	CachedBodyFont = ResolveFontAsset(Theme.BodyFontPath);

	const FString TexturePaths[] = {
		Theme.TitleWordmarkPath, Theme.TitlePanelPath, Theme.PrimaryButtonFramePath,
		Theme.HudBarFramePath, Theme.SunMoonDialBgPath, Theme.SunMoonDialNeedlePath,
		Theme.SeasonSpringIconPath, Theme.SeasonSummerIconPath, Theme.SeasonAutumnIconPath, Theme.SeasonWinterIconPath,
		Theme.WeatherClearIconPath, Theme.WeatherMistIconPath, Theme.WeatherRainIconPath, Theme.WeatherSnowIconPath,
		Theme.ReticleIdlePath, Theme.ReticleTargetPath, Theme.InteractPromptFramePath, Theme.PassTimeDialPath,
		Theme.CompassRibbonFramePath, Theme.CompassTicksPath, Theme.CompassCenterMarkPath,
		Theme.ModalFramePath, Theme.DividerLinePath, Theme.KeycapBadgePath, Theme.CursorDefaultPath,
		Theme.StateIdlePath, Theme.StateHoverPath, Theme.StatePressedPath, Theme.StateSelectedPath, Theme.StateDisabledPath,
		Theme.CheckboxOffPath, Theme.CheckboxOnPath, Theme.DropdownArrowPath, Theme.SliderTrackPath, Theme.SliderThumbPath
	};
	for (const FString& Path : TexturePaths)
	{
		ResolveTexture(Path);
	}
}

UTexture2D* UMurimUIStyleHelper::ResolveTexture(const FString& AssetPath)
{
	if (AssetPath.IsEmpty())
	{
		return nullptr;
	}
	if (const TObjectPtr<UTexture2D>* Existing = CachedTextures.Find(AssetPath))
	{
		return Existing->Get();
	}
	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(AssetPath));
	if (PackageName.IsEmpty() || !FPackageName::DoesPackageExist(PackageName))
	{
		return nullptr;
	}
	UTexture2D* Loaded = LoadObject<UTexture2D>(nullptr, *AssetPath);
	if (Loaded)
	{
		CachedTextures.Add(AssetPath, Loaded);
	}
	return Loaded;
}

UFont* UMurimUIStyleHelper::ResolveFontAsset(const FString& AssetPath)
{
	if (AssetPath.IsEmpty())
	{
		return nullptr;
	}
	const FString PackageName = FPackageName::ObjectPathToPackageName(AssetPath);
	if (PackageName.IsEmpty())
	{
		return nullptr;
	}

	UFontFace* FaceAsset = nullptr;
	if (FPackageName::DoesPackageExist(PackageName))
	{
		UObject* Loaded = LoadObject<UObject>(nullptr, *AssetPath);
		if (UFont* FontAsset = Cast<UFont>(Loaded))
		{
			if (HasValidCompositeFont(FontAsset))
			{
				return FontAsset;
			}
		}
		else
		{
			FaceAsset = Cast<UFontFace>(Loaded);
		}
	}

	// Imported UFont assets may be missing or have a null-face CompositeFont; resolve the sibling *_Face UFontFace.
	if (!FaceAsset)
	{
		const FString SiblingPackage = PackageName + TEXT("_Face");
		if (FPackageName::DoesPackageExist(SiblingPackage))
		{
			const FString SiblingObjectPath = FString::Printf(
				TEXT("%s.%s"),
				*SiblingPackage,
				*FPackageName::GetLongPackageAssetName(SiblingPackage));
			FaceAsset = LoadObject<UFontFace>(nullptr, *SiblingObjectPath);
		}
	}

	if (!HasValidFontFaceData(FaceAsset))
	{
		return nullptr;
	}

	UFont* Wrapper = NewObject<UFont>(this);
	Wrapper->FontCacheType = EFontCacheType::Runtime;
	Wrapper->RuntimeFontSource = ERuntimeFontSource::Asset;
	Wrapper->LegacyFontSize = 16;
	Wrapper->LegacyFontName = FName(TEXT("Regular"));
	FTypefaceEntry Entry(FName(TEXT("Regular")));
	Entry.Font = FFontData(FaceAsset);
	// FaceAsset stays rooted for GC via UFont::CompositeFont's UPROPERTY chain while Cached*Font holds Wrapper.
	Wrapper->GetMutableInternalCompositeFont().DefaultTypeface.Fonts.Add(MoveTemp(Entry));
	return Wrapper;
}

FSlateFontInfo UMurimUIStyleHelper::BuildDisplayFontInfo(int32 PointSize) const
{
	const float ClampedPt = static_cast<float>(FMath::Clamp(PointSize, 10, 72));
	if (CachedDisplayFont)
	{
		return FSlateFontInfo(CachedDisplayFont, ClampedPt, FName(TEXT("Regular")));
	}
	return FCoreStyle::GetDefaultFontStyle(TEXT("Bold"), ClampedPt);
}

FSlateFontInfo UMurimUIStyleHelper::BuildBodyFontInfo(int32 PointSize) const
{
	const float ClampedPt = static_cast<float>(FMath::Clamp(PointSize, 10, 48));
	if (CachedBodyFont)
	{
		return FSlateFontInfo(CachedBodyFont, ClampedPt, FName(TEXT("Regular")));
	}
	return FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), ClampedPt);
}

FMurimControlVisualSpec UMurimUIStyleHelper::GetControlVisualSpec(EMurimControlState State) const
{
	FMurimControlVisualSpec Spec;
	Spec.State = State;
	switch (State)
	{
		case EMurimControlState::Hover:
			Spec.BackgroundColor = Theme.HoverSlate;
			Spec.BorderColor = Theme.BronzeGoldHighlight;
			Spec.TextColor = Theme.BrightIvoryHighlight;
			Spec.BorderWidthPx = 2.0f;
			Spec.CornerRadiusPx = 4.0f;
			Spec.NonColorMarker = TEXT("\u25C6"); // ◆ corner flourish
			Spec.FrameTexturePath = Theme.StateHoverPath;
			break;
		case EMurimControlState::Pressed:
			Spec.BackgroundColor = Theme.PressedInk;
			Spec.BorderColor = Theme.BronzeGoldShadow;
			Spec.TextColor = Theme.WarmIvoryText;
			Spec.BorderWidthPx = 2.5f;
			Spec.CornerRadiusPx = 2.0f;
			Spec.NonColorMarker = TEXT("\u25AA"); // ▪ recessed
			Spec.FrameTexturePath = Theme.StatePressedPath;
			break;
		case EMurimControlState::Selected:
			Spec.BackgroundColor = Theme.HoverSlate;
			Spec.BorderColor = Theme.CinnabarBrightRim;
			Spec.TextColor = Theme.BrightIvoryHighlight;
			Spec.BorderWidthPx = 3.0f;
			Spec.CornerRadiusPx = 3.0f;
			Spec.NonColorMarker = TEXT("\u25CF"); // ● cinnabar seal-stamp
			Spec.FrameTexturePath = Theme.StateSelectedPath;
			break;
		case EMurimControlState::Disabled:
		{
			// V-P2-2 / I6: Full-alpha lifted muted ink text + opaque #1E1C1A card backing preserve >= 4.5:1 rendered contrast over Winter snow.
			const FLinearColor OpaqueMuted(Theme.DisabledMutedSlate.R, Theme.DisabledMutedSlate.G, Theme.DisabledMutedSlate.B, 1.0f);
			Spec.BackgroundColor = FLinearColor(Theme.PanelSlate.R, Theme.PanelSlate.G, Theme.PanelSlate.B, 1.0f);
			Spec.BorderColor = OpaqueMuted;
			Spec.TextColor = FMath::Lerp(OpaqueMuted, Theme.WarmIvoryText, 0.35f);
			Spec.TextColor.A = 1.0f;
			Spec.BorderWidthPx = 1.0f;
			Spec.CornerRadiusPx = 2.0f;
			Spec.NonColorMarker = TEXT("--");
			Spec.FrameTexturePath = Theme.StateDisabledPath;
			break;
		}
		case EMurimControlState::Idle:
		default:
			Spec.BackgroundColor = Theme.PanelSlate;
			Spec.BorderColor = Theme.BronzeGold;
			Spec.TextColor = Theme.WarmIvoryText;
			Spec.BorderWidthPx = 1.0f;
			Spec.CornerRadiusPx = 3.0f;
			Spec.NonColorMarker = TEXT("");
			Spec.FrameTexturePath = Theme.StateIdlePath;
			break;
	}
	return Spec;
}

bool UMurimUIStyleHelper::IsStateApplicable(EMurimControlType ControlType, EMurimControlState State)
{
	if (State == EMurimControlState::Idle || State == EMurimControlState::Hover || State == EMurimControlState::Pressed)
	{
		return true;
	}
	if (State == EMurimControlState::Selected)
	{
		return ControlType == EMurimControlType::PassTimePreset
			|| ControlType == EMurimControlType::TabButton
			|| ControlType == EMurimControlType::CheckboxToggle
			|| ControlType == EMurimControlType::Dropdown
			|| ControlType == EMurimControlType::ActionButton;
	}
	return ControlType == EMurimControlType::ActionButton
		|| ControlType == EMurimControlType::Dropdown
		|| ControlType == EMurimControlType::CheckboxToggle
		|| ControlType == EMurimControlType::Slider;
}

FSlateBrush UMurimUIStyleHelper::MakeNineSliceBrush(
	const FString& AssetPath,
	const FMargin& SliceMargin,
	const FLinearColor& FallbackFill,
	const FLinearColor& FallbackBorder,
	float BorderWidthPx)
{
	FSlateBrush Brush;
	if (UTexture2D* Tex = ResolveTexture(AssetPath))
	{
		Brush.SetResourceObject(Tex);
		Brush.SetImageSize(FVector2D(Tex->GetSizeX(), Tex->GetSizeY()));
		Brush.DrawAs = ESlateBrushDrawType::Box;
		Brush.Margin = SliceMargin;
		Brush.TintColor = FSlateColor(FLinearColor::White);
		return Brush;
	}
	Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
	Brush.TintColor = FSlateColor(FallbackFill);
	Brush.OutlineSettings = FSlateBrushOutlineSettings(3.0f, FallbackBorder, BorderWidthPx);
	return Brush;
}

FSlateBrush UMurimUIStyleHelper::MakeImageBrush(
	const FString& AssetPath,
	const FVector2D& SizePx,
	const FLinearColor& Tint)
{
	FSlateBrush Brush;
	if (UTexture2D* Tex = ResolveTexture(AssetPath))
	{
		Brush.SetResourceObject(Tex);
		Brush.SetImageSize(SizePx);
		Brush.DrawAs = ESlateBrushDrawType::Image;
		Brush.TintColor = FSlateColor(Tint);
		return Brush;
	}
	Brush.SetImageSize(SizePx);
	Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
	Brush.TintColor = FSlateColor(FLinearColor(Tint.R, Tint.G, Tint.B, Tint.A * 0.85f));
	Brush.OutlineSettings = FSlateBrushOutlineSettings(2.0f, Theme.BronzeGold, 1.0f);
	return Brush;
}

FButtonStyle UMurimUIStyleHelper::BuildInkButtonStyle(
	bool bSelected,
	bool bEnabled,
	bool bUsePrimaryFrame,
	bool bForceVisualState,
	EMurimControlState ForcedState)
{
	const EMurimControlState EffectiveNormal = bForceVisualState
		? ForcedState
		: (bSelected ? EMurimControlState::Selected : EMurimControlState::Idle);
	const FMurimControlVisualSpec IdleSpec = GetControlVisualSpec(EffectiveNormal);
	const FMurimControlVisualSpec HoverSpec = GetControlVisualSpec(EMurimControlState::Hover);
	const FMurimControlVisualSpec PressSpec = GetControlVisualSpec(EMurimControlState::Pressed);
	const FMurimControlVisualSpec DisSpec = GetControlVisualSpec(EMurimControlState::Disabled);

	const bool bUsePrimaryForNormal = bUsePrimaryFrame && EffectiveNormal == EMurimControlState::Idle;
	const FString& NormalTex = bUsePrimaryForNormal ? Theme.PrimaryButtonFramePath : IdleSpec.FrameTexturePath;
	const FMargin& NormalMargin = bUsePrimaryForNormal ? Theme.PrimaryBtnMargin : Theme.StateFrameMargin;

	FButtonStyle Style = FButtonStyle::GetDefault();
	const bool bRenderDisabled = !bEnabled || (bForceVisualState && ForcedState == EMurimControlState::Disabled);
	const FSlateBrush DisabledBrush = MakeNineSliceBrush(
	    DisSpec.FrameTexturePath, Theme.StateFrameMargin, DisSpec.BackgroundColor, DisSpec.BorderColor, DisSpec.BorderWidthPx);
	if (bRenderDisabled)
	{
		Style.SetNormal(DisabledBrush);
		Style.SetHovered(DisabledBrush);
		Style.SetPressed(DisabledBrush);
		Style.SetDisabled(DisabledBrush);
		Style.SetNormalPadding(FMargin(17.0f, 7.0f));
		Style.SetPressedPadding(FMargin(17.0f, 7.0f));
		Style.SetNormalForeground(FSlateColor(DisSpec.TextColor));
		Style.SetHoveredForeground(FSlateColor(DisSpec.TextColor));
		Style.SetPressedForeground(FSlateColor(DisSpec.TextColor));
		Style.SetDisabledForeground(FSlateColor(DisSpec.TextColor));
	}
	else
	{
		Style.SetNormal(MakeNineSliceBrush(NormalTex, NormalMargin, IdleSpec.BackgroundColor, IdleSpec.BorderColor, IdleSpec.BorderWidthPx));
		Style.SetHovered(MakeNineSliceBrush(HoverSpec.FrameTexturePath, Theme.StateFrameMargin, HoverSpec.BackgroundColor, HoverSpec.BorderColor, HoverSpec.BorderWidthPx));
		Style.SetPressed(MakeNineSliceBrush(PressSpec.FrameTexturePath, Theme.StateFrameMargin, PressSpec.BackgroundColor, PressSpec.BorderColor, PressSpec.BorderWidthPx));
		Style.SetDisabled(DisabledBrush);
		Style.SetNormalPadding(FMargin(17.0f, 7.0f));
		Style.SetPressedPadding(FMargin(17.0f, 8.0f, 17.0f, 6.0f));
		Style.SetNormalForeground(FSlateColor(IdleSpec.TextColor));
		Style.SetHoveredForeground(FSlateColor(HoverSpec.TextColor));
		Style.SetPressedForeground(FSlateColor(PressSpec.TextColor));
		Style.SetDisabledForeground(FSlateColor(DisSpec.TextColor));
	}
	return Style;
}

FCheckBoxStyle UMurimUIStyleHelper::BuildCheckboxStyle()
{
	FCheckBoxStyle Style = FCheckBoxStyle::GetDefault();
	const FVector2D BoxSize(24.0, 24.0);
	Style.SetUncheckedImage(MakeImageBrush(Theme.CheckboxOffPath, BoxSize, Theme.WarmIvoryText));
	Style.SetUncheckedHoveredImage(MakeImageBrush(Theme.CheckboxOffPath, BoxSize, Theme.BronzeGoldHighlight));
	Style.SetUncheckedPressedImage(MakeImageBrush(Theme.CheckboxOffPath, BoxSize, Theme.BronzeGoldShadow));
	Style.SetCheckedImage(MakeImageBrush(Theme.CheckboxOnPath, BoxSize, Theme.CinnabarBrightRim));
	Style.SetCheckedHoveredImage(MakeImageBrush(Theme.CheckboxOnPath, BoxSize, Theme.BrightIvoryHighlight));
	Style.SetCheckedPressedImage(MakeImageBrush(Theme.CheckboxOnPath, BoxSize, Theme.CinnabarSeal));
	Style.SetForegroundColor(FSlateColor(Theme.WarmIvoryText));
	return Style;
}

FComboBoxStyle UMurimUIStyleHelper::BuildComboBoxStyle()
{
	FComboBoxStyle Style = FComboBoxStyle::GetDefault();
	FComboButtonStyle ComboBtn = FComboButtonStyle::GetDefault();
	ComboBtn.SetButtonStyle(BuildInkButtonStyle(false, true, false));
	ComboBtn.SetDownArrowImage(MakeImageBrush(
		Theme.DropdownArrowPath,
		FVector2D(16.0, 16.0),
		ResolveTexture(Theme.DropdownArrowPath) ? FLinearColor::White : Theme.WarmIvoryText));
	ComboBtn.SetMenuBorderBrush(MakeNineSliceBrush(Theme.ModalFramePath, Theme.ModalFrameMargin, Theme.PanelSlate, Theme.BronzeGold, 1.5f));
	ComboBtn.SetMenuBorderPadding(FMargin(4.0f));
	ComboBtn.SetContentPadding(FMargin(8.0f, 4.0f));
	Style.SetComboButtonStyle(ComboBtn);
	Style.SetContentPadding(FMargin(8.0f, 4.0f));
	Style.SetMenuRowPadding(FMargin(6.0f, 4.0f));
	return Style;
}

FTableRowStyle UMurimUIStyleHelper::BuildDropdownRowStyle()
{
	FTableRowStyle RowStyle = FTableRowStyle::GetDefault();
	const FSlateBrush EvenBrush = MakeNineSliceBrush(Theme.StateIdlePath, Theme.StateFrameMargin, Theme.PanelSlate, Theme.BronzeGoldShadow, 0.5f);
	const FSlateBrush HoveredBrush = MakeNineSliceBrush(Theme.StateHoverPath, Theme.StateFrameMargin, Theme.HoverSlate, Theme.BronzeGoldHighlight, 1.5f);
	const FSlateBrush SelectedBrush = MakeNineSliceBrush(Theme.StateSelectedPath, Theme.StateFrameMargin, Theme.HoverSlate, Theme.CinnabarBrightRim, 2.0f);

	RowStyle.SetEvenRowBackgroundBrush(EvenBrush);
	RowStyle.SetOddRowBackgroundBrush(EvenBrush);
	RowStyle.SetEvenRowBackgroundHoveredBrush(HoveredBrush);
	RowStyle.SetOddRowBackgroundHoveredBrush(HoveredBrush);
	RowStyle.SetActiveBrush(SelectedBrush);
	RowStyle.SetActiveHoveredBrush(SelectedBrush);
	RowStyle.SetInactiveBrush(SelectedBrush);
	RowStyle.SetInactiveHoveredBrush(HoveredBrush);
	RowStyle.SetTextColor(FSlateColor(Theme.WarmIvoryText));
	RowStyle.SetSelectedTextColor(FSlateColor(Theme.BrightIvoryHighlight));
	return RowStyle;
}

FSliderStyle UMurimUIStyleHelper::BuildSliderStyle()
{
	FSliderStyle Style = FSliderStyle::GetDefault();
	FSlateBrush NormalBar = MakeNineSliceBrush(Theme.SliderTrackPath, Theme.SliderTrackMargin, Theme.PressedInk, Theme.BronzeGoldShadow, 1.0f);
	NormalBar.TintColor = FSlateColor(Theme.WarmIvoryText);
	FSlateBrush HoveredBar = MakeNineSliceBrush(Theme.SliderTrackPath, Theme.SliderTrackMargin, Theme.HoverSlate, Theme.BronzeGoldHighlight, 1.5f);
	HoveredBar.TintColor = FSlateColor(Theme.BronzeGoldHighlight);
	FSlateBrush DisabledBar = MakeNineSliceBrush(Theme.SliderTrackPath, Theme.SliderTrackMargin, Theme.PanelSlate, Theme.DisabledMutedSlate, 1.0f);
	DisabledBar.TintColor = FSlateColor(FLinearColor(0.35f, 0.33f, 0.30f, 0.45f));

	Style.SetNormalBarImage(NormalBar);
	Style.SetHoveredBarImage(HoveredBar);
	Style.SetDisabledBarImage(DisabledBar);
	Style.SetNormalThumbImage(MakeImageBrush(Theme.SliderThumbPath, FVector2D(20.0, 20.0), Theme.BronzeGoldHighlight));
	Style.SetHoveredThumbImage(MakeImageBrush(Theme.SliderThumbPath, FVector2D(24.0, 24.0), Theme.BrightIvoryHighlight));
	Style.SetDisabledThumbImage(MakeImageBrush(Theme.SliderThumbPath, FVector2D(16.0, 16.0), FLinearColor(0.45f, 0.42f, 0.39f, 0.45f)));
	Style.SetBarThickness(7.0f);
	return Style;
}

#if !UE_BUILD_SHIPPING
FCheckBoxStyle UMurimUIStyleHelper::BuildCheckboxStyleForState(EMurimControlState State)
{
	FCheckBoxStyle Style = BuildCheckboxStyle();
	const FVector2D BoxSize(24.0, 24.0);
	FLinearColor UncheckedTint = Theme.WarmIvoryText;
	FLinearColor CheckedTint = Theme.CinnabarBrightRim;
	if (State == EMurimControlState::Hover)
	{
		UncheckedTint = Theme.BronzeGoldHighlight;
		CheckedTint = Theme.BrightIvoryHighlight;
	}
	else if (State == EMurimControlState::Pressed)
	{
		UncheckedTint = Theme.BronzeGoldShadow;
		CheckedTint = Theme.CinnabarSeal;
	}
	else if (State == EMurimControlState::Selected)
	{
		UncheckedTint = Theme.CinnabarBrightRim;
		CheckedTint = Theme.CinnabarBrightRim;
	}
	else if (State == EMurimControlState::Disabled)
	{
		UncheckedTint = Theme.DisabledMutedSlate;
		CheckedTint = Theme.DisabledMutedSlate;
	}
	Style.SetUncheckedImage(MakeImageBrush(State == EMurimControlState::Selected ? Theme.CheckboxOnPath : Theme.CheckboxOffPath, BoxSize, UncheckedTint));
	Style.SetCheckedImage(MakeImageBrush(Theme.CheckboxOnPath, BoxSize, CheckedTint));
	return Style;
}

FComboBoxStyle UMurimUIStyleHelper::BuildComboBoxStyleForState(EMurimControlState State)
{
	FComboBoxStyle Style = BuildComboBoxStyle();
	FComboButtonStyle ComboBtn = Style.ComboButtonStyle;
	ComboBtn.SetButtonStyle(BuildInkButtonStyle(State == EMurimControlState::Selected, State != EMurimControlState::Disabled, false, true, State));
	const FMurimControlVisualSpec Spec = GetControlVisualSpec(State);
	ComboBtn.SetDownArrowImage(MakeImageBrush(Theme.DropdownArrowPath, FVector2D(16.0, 16.0), Spec.BorderColor));
	Style.SetComboButtonStyle(ComboBtn);
	return Style;
}

FSliderStyle UMurimUIStyleHelper::BuildSliderStyleForState(EMurimControlState State)
{
	FSliderStyle Style = BuildSliderStyle();
	const FMurimControlVisualSpec Spec = GetControlVisualSpec(State);

	FLinearColor BarTint = Theme.WarmIvoryText;
	FLinearColor ThumbTint = Theme.BronzeGoldHighlight;
	FVector2D ThumbSize(20.0, 20.0);
	FLinearColor BarFill = Theme.PanelSlate;

	if (State == EMurimControlState::Hover)
	{
		BarFill = Theme.HoverSlate;
		BarTint = Theme.BronzeGoldHighlight;
		ThumbTint = Theme.BrightIvoryHighlight;
		ThumbSize = FVector2D(24.0, 24.0);
	}
	else if (State == EMurimControlState::Pressed)
	{
		BarFill = Theme.PressedInk;
		BarTint = Theme.BronzeGoldShadow;
		ThumbTint = Theme.CinnabarSeal;
		ThumbSize = FVector2D(18.0, 18.0);
	}
	else if (State == EMurimControlState::Selected)
	{
		BarFill = Theme.HoverSlate;
		BarTint = Theme.CinnabarBrightRim;
		ThumbTint = Theme.CinnabarBrightRim;
		ThumbSize = FVector2D(22.0, 22.0);
	}
	else if (State == EMurimControlState::Disabled)
	{
		BarFill = Spec.BackgroundColor;
		BarTint = FLinearColor(0.35f, 0.33f, 0.30f, 0.45f);
		ThumbTint = FLinearColor(0.45f, 0.42f, 0.39f, 0.45f);
		ThumbSize = FVector2D(16.0, 16.0);
	}

	FSlateBrush BarBrush = MakeNineSliceBrush(Theme.SliderTrackPath, Theme.SliderTrackMargin, BarFill, Spec.BorderColor, Spec.BorderWidthPx);
	BarBrush.TintColor = FSlateColor(BarTint);
	const FSlateBrush ThumbBrush = MakeImageBrush(Theme.SliderThumbPath, ThumbSize, ThumbTint);
	Style.SetNormalBarImage(BarBrush);
	Style.SetHoveredBarImage(BarBrush);
	Style.SetDisabledBarImage(BarBrush);
	Style.SetNormalThumbImage(ThumbBrush);
	Style.SetHoveredThumbImage(ThumbBrush);
	Style.SetDisabledThumbImage(ThumbBrush);
	return Style;
}
#endif

FMurimInkButtonRefs UMurimUIStyleHelper::ConstructInkButton(
	UWidgetTree* Tree,
	FName BaseName,
	const FString& Label,
	int32 FontPt,
	bool bIncludeIcon)
{
	FMurimInkButtonRefs Refs;
	if (!Tree)
	{
		return Refs;
	}

	const FString BaseStr = BaseName.ToString();
	Refs.OuterFrame = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), FName(*(BaseStr + TEXT("_Frame"))));
	Refs.Button = Tree->ConstructWidget<UButton>(UButton::StaticClass(), BaseName);
	UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), FName(*(BaseStr + TEXT("_Row"))));
	Refs.StateBadgeText = ConstructStyledText(Tree, FName(*(BaseStr + TEXT("_Badge"))), TEXT(""), FMath::Max(12, FontPt - 2), false);
	Refs.LabelText = ConstructStyledText(Tree, FName(*(BaseStr + TEXT("_Label"))), Label, FontPt, false);

	if (bIncludeIcon)
	{
		Refs.IconImage = Tree->ConstructWidget<UImage>(UImage::StaticClass(), FName(*(BaseStr + TEXT("_Icon"))));
		if (UHorizontalBoxSlot* IconSlot = Row->AddChildToHorizontalBox(Refs.IconImage))
		{
			IconSlot->SetPadding(FMargin(0.0f, 0.0f, 6.0f, 0.0f));
			IconSlot->SetVerticalAlignment(VAlign_Center);
		}
	}
	if (UHorizontalBoxSlot* BadgeSlot = Row->AddChildToHorizontalBox(Refs.StateBadgeText))
	{
		BadgeSlot->SetPadding(FMargin(0.0f, 0.0f, 4.0f, 0.0f));
		BadgeSlot->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* LabelSlot = Row->AddChildToHorizontalBox(Refs.LabelText))
	{
		LabelSlot->SetVerticalAlignment(VAlign_Center);
	}

	Refs.Button->SetContent(Row);
	Refs.OuterFrame->SetContent(Refs.Button);
	Refs.OuterFrame->SetPadding(FMargin(0.0f));
	ApplyInkButtonVisualState(Refs, EMurimControlState::Idle, false);
	return Refs;
}

void UMurimUIStyleHelper::ApplyInkButtonVisualState(
	const FMurimInkButtonRefs& Refs,
	EMurimControlState State,
	bool bUsePrimaryFrame,
	bool bForceVisualState)
{
	const FMurimControlVisualSpec Spec = GetControlVisualSpec(State);
	const bool bSelected = (State == EMurimControlState::Selected);
	const bool bEnabled = (State != EMurimControlState::Disabled);

	if (Refs.OuterFrame)
	{
		if (State == EMurimControlState::Disabled)
		{
			FSlateBrush BackingBrush;
			BackingBrush.DrawAs = ESlateBrushDrawType::RoundedBox;
			BackingBrush.TintColor = FSlateColor(Spec.BackgroundColor);
			const bool bHasDisabledTex = ResolveTexture(Spec.FrameTexturePath) != nullptr;
			// Preserve the broken dashed texture border cleanly instead of painting a solid outline over it.
			BackingBrush.OutlineSettings = bHasDisabledTex
				? FSlateBrushOutlineSettings(Spec.CornerRadiusPx, FLinearColor::Transparent, 0.0f)
				: FSlateBrushOutlineSettings(Spec.CornerRadiusPx, Spec.BorderColor, Spec.BorderWidthPx);
			Refs.OuterFrame->SetBrush(BackingBrush);
		}
		else
		{
			Refs.OuterFrame->SetBrush(FSlateNoResource());
		}
		Refs.OuterFrame->SetPadding(FMargin(0.0f));
	}
	if (Refs.Button)
	{
		Refs.Button->SetStyle(BuildInkButtonStyle(bSelected, bEnabled, bUsePrimaryFrame, bForceVisualState, State));
		// Keep Enabled=true with HitTestInvisible when Disabled so Slate's DisabledEffect does not crush text/dashed-border luminance below 4.5:1.
		Refs.Button->SetIsEnabled(true);
		Refs.Button->SetVisibility(bEnabled ? ESlateVisibility::Visible : ESlateVisibility::HitTestInvisible);
	}
	if (Refs.StateBadgeText)
	{
		Refs.StateBadgeText->SetText(FText::FromString(Spec.NonColorMarker));
		const FLinearColor BadgeColor = (State == EMurimControlState::Disabled)
			? Spec.TextColor
			: (bSelected ? Theme.CinnabarBrightRim : Spec.BorderColor);
		Refs.StateBadgeText->SetColorAndOpacity(FSlateColor(BadgeColor));
		Refs.StateBadgeText->SetVisibility(Spec.NonColorMarker.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible);
	}
	if (Refs.LabelText)
	{
		Refs.LabelText->SetColorAndOpacity(FSlateColor(Spec.TextColor));
	}
}

UTextBlock* UMurimUIStyleHelper::ConstructStyledText(
	UWidgetTree* Tree,
	FName WidgetName,
	const FString& InitialText,
	int32 FontPt,
	bool bDisplayFont)
{
	if (!Tree)
	{
		return nullptr;
	}
	UTextBlock* TextWidget = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), WidgetName);
	TextWidget->SetText(FText::FromString(InitialText));
	TextWidget->SetFont(bDisplayFont ? BuildDisplayFontInfo(FontPt) : BuildBodyFontInfo(FontPt));
	TextWidget->SetColorAndOpacity(FSlateColor(Theme.WarmIvoryText));
	return TextWidget;
}

USizeBox* UMurimUIStyleHelper::ConstructDividerLine(
	UWidgetTree* Tree,
	FName WidgetName,
	float WidthPx,
	UImage** OutImage)
{
	if (!Tree)
	{
		return nullptr;
	}
	const float ClampedWidth = FMath::Max(64.0f, WidthPx);
	const FString SizerName = WidgetName.ToString() + TEXT("_Sizer");
	USizeBox* Sizer = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), FName(*SizerName));
	Sizer->SetWidthOverride(ClampedWidth);
	Sizer->SetHeightOverride(18.0f);

	UImage* Line = Tree->ConstructWidget<UImage>(UImage::StaticClass(), WidgetName);
	Line->SetBrush(MakeImageBrush(Theme.DividerLinePath, FVector2D(ClampedWidth, 18.0), FLinearColor::White));
	if (USizeBoxSlot* Slot = Cast<USizeBoxSlot>(Sizer->AddChild(Line)))
	{
		Slot->SetHorizontalAlignment(HAlign_Fill);
		Slot->SetVerticalAlignment(VAlign_Center);
	}
	if (OutImage)
	{
		*OutImage = Line;
	}
	return Sizer;
}

TArray<FMurimControlsRefRow> UMurimUIStyleHelper::GetControlsReferenceRows()
{
	TArray<FMurimControlsRefRow> Rows;
	Rows.Reserve(12);

	const FMurimControlsRefRow NavRows[] = {
		{TEXT("Mouse Move"), TEXT("Look (Yaw & Pitch)"), TEXT("Live City")},
		{TEXT("W / A / S / D"), TEXT("Move Horizontally (View-Relative)"), TEXT("Live City")},
		{TEXT("Space / C"), TEXT("Fly Up / Down (World-Vertical)"), TEXT("Live City")},
		{TEXT("Shift (Hold)"), TEXT("Fast Flight Boost (2.50\u00D7)"), TEXT("Live City")},
		{TEXT("Alt (Hold)"), TEXT("Slow Precision Inspection (0.35\u00D7)"), TEXT("Live City")},
		{TEXT("Mouse Wheel"), TEXT("Step Session Flight Speed (150\u20133600 cm/s)"), TEXT("Live City")},
		{TEXT("Home"), TEXT("Return to Twin-Ford Wharf Overview"), TEXT("Live City")},
	};
	const FMurimControlsRefRow WorldSystemRows[] = {
		{TEXT("E"), TEXT("Open / Close Targeted Door"), TEXT("Live City")},
		{TEXT("T"), TEXT("Open / Close Pass Time Modal"), TEXT("Live City / Modal")},
		{TEXT("F10"), TEXT("Hide / Restore Exploration HUD"), TEXT("Live City")},
		{TEXT("Esc"), TEXT("System Menu / Close Modal"), TEXT("Global")},
		{TEXT("Settings \u2192 Graphics"), TEXT("5-Tier Scalability & Upscaler Controls"), TEXT("Menu")},
	};

	Rows.Append(NavRows, UE_ARRAY_COUNT(NavRows));
	Rows.Append(WorldSystemRows, UE_ARRAY_COUNT(WorldSystemRows));
	return Rows;
}

void UMurimUIStyleHelper::NotifyPointerOverHud(UWorld* World, bool bOverHud)
{
	(void)World;
	(void)bOverHud;
}
