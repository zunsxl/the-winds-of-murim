#include "UI/MurimReticlePromptWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Camera/MurimGhostCamera.h"
#include "Hero/MurimHeroCharacter.h"
#include "Components/Border.h"
#include "Components/BorderSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/MurimGameMode.h"
#include "Engine/World.h"
#include "UI/MurimUIStyleHelper.h"

namespace
{
void BuildReticleOverlaySection(UWidgetTree* WidgetTree, UMurimUIStyleHelper* Helper, UVerticalBox* CenterStack,
                                TObjectPtr<UImage>& OutReticleImage, TObjectPtr<UTextBlock>& OutFallbackSymbol)
{
	USizeBox* ReticleSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("ReticleSizer"));
	ReticleSizer->SetWidthOverride(40.0f);
	ReticleSizer->SetHeightOverride(40.0f);
	if (UVerticalBoxSlot* RetSlot = CenterStack->AddChildToVerticalBox(ReticleSizer))
	{
		RetSlot->SetHorizontalAlignment(HAlign_Center);
	}

	UOverlay* ReticleOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("ReticleOverlay"));
	ReticleSizer->AddChild(ReticleOverlay);

	// Subtle translucent sumi-ink halo ring guarantees ART-029 idle reticle readability on both snow and night water.
	UBorder* ContrastHalo = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ReticleContrastHalo"));
	USizeBox* HaloSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("ReticleHaloSizer"));
	HaloSizer->SetWidthOverride(28.0f);
	HaloSizer->SetHeightOverride(28.0f);
	FSlateBrush HaloBrush;
	HaloBrush.DrawAs = ESlateBrushDrawType::RoundedBox;
	HaloBrush.TintColor = FSlateColor(FLinearColor(0.04f, 0.035f, 0.03f, 0.42f));
	HaloBrush.OutlineSettings = FSlateBrushOutlineSettings(14.0f, FLinearColor(0.90f, 0.80f, 0.58f, 0.72f), 1.25f);
	ContrastHalo->SetBrush(HaloBrush);
	HaloSizer->AddChild(ContrastHalo);
	if (UOverlaySlot* HaloSlot = ReticleOverlay->AddChildToOverlay(HaloSizer))
	{
		HaloSlot->SetHorizontalAlignment(HAlign_Center);
		HaloSlot->SetVerticalAlignment(VAlign_Center);
	}

	OutReticleImage = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("ReticleImage"));
	if (UOverlaySlot* ImgSlot = ReticleOverlay->AddChildToOverlay(OutReticleImage))
	{
		ImgSlot->SetHorizontalAlignment(HAlign_Center);
		ImgSlot->SetVerticalAlignment(VAlign_Center);
	}

	OutFallbackSymbol = Helper->ConstructStyledText(WidgetTree, TEXT("ReticleFallbackSymbol"), TEXT("+"), 18, false);
	OutFallbackSymbol->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* SymSlot = ReticleOverlay->AddChildToOverlay(OutFallbackSymbol))
	{
		SymSlot->SetHorizontalAlignment(HAlign_Center);
		SymSlot->SetVerticalAlignment(VAlign_Center);
	}
}

ESlateVisibility ShownOrCollapsed(bool bShown)
{
	return bShown ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed;
}

void ShowReticleHalo(const UWidgetTree* WidgetTree, bool bShown)
{
	if (UWidget* HaloSizer = WidgetTree ? WidgetTree->FindWidget(TEXT("ReticleHaloSizer")) : nullptr)
	{
		HaloSizer->SetVisibility(ShownOrCollapsed(bShown));
	}
}
} // namespace

UMurimReticlePromptWidget::UMurimReticlePromptWidget(const FObjectInitializer& ObjectInitializer)
    : Super(ObjectInitializer)
{
	SetVisibility(ESlateVisibility::SelfHitTestInvisible);
}

void UMurimReticlePromptWidget::BuildWidgetTree()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();

	UCanvasPanel* RootCanvas =
	    WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("ReticleRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	UVerticalBox* CenterStack =
	    WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ReticleCenterStack"));
	if (UCanvasPanelSlot* CenterSlot = RootCanvas->AddChildToCanvas(CenterStack))
	{
		CenterSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		CenterSlot->SetAlignment(FVector2D(0.5f, 0.25f));
		CenterSlot->SetAutoSize(true);
	}

	BuildReticleOverlaySection(WidgetTree, Helper, CenterStack, ReticleImage, ReticleFallbackSymbol);

	PromptFrameBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("DoorPromptFrame"));
	PromptFrameBorder->SetPadding(FMargin(12.0f, 6.0f));
	PromptFrameBorder->SetVisibility(ESlateVisibility::Collapsed);
	if (UVerticalBoxSlot* PromptSlot = CenterStack->AddChildToVerticalBox(PromptFrameBorder))
	{
		PromptSlot->SetHorizontalAlignment(HAlign_Center);
		PromptSlot->SetPadding(FMargin(0.0f, 10.0f, 0.0f, 0.0f));
	}

	UHorizontalBox* PromptRow =
	    WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PromptRow"));
	PromptFrameBorder->SetContent(PromptRow);

	KeycapBadgeBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PromptKeycapBadge"));
	KeycapBadgeBorder->SetPadding(FMargin(7.0f, 2.0f));
	KeycapText = Helper->ConstructStyledText(WidgetTree, TEXT("PromptKeycapText"), TEXT("E"), Theme.BodySmallPt, true);
	KeycapText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	if (UBorderSlot* KeySlot = Cast<UBorderSlot>(KeycapBadgeBorder->SetContent(KeycapText)))
	{
		KeySlot->SetHorizontalAlignment(HAlign_Center);
		KeySlot->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* BadgeBoxSlot = PromptRow->AddChildToHorizontalBox(KeycapBadgeBorder))
	{
		BadgeBoxSlot->SetPadding(FMargin(0.0f, 0.0f, 8.0f, 0.0f));
		BadgeBoxSlot->SetVerticalAlignment(VAlign_Center);
	}

	PromptVerbText =
	    Helper->ConstructStyledText(WidgetTree, TEXT("PromptVerbText"), TEXT("Open Door"), Theme.BodyHudPt, false);
	if (UHorizontalBoxSlot* VerbSlot = PromptRow->AddChildToHorizontalBox(PromptVerbText))
	{
		VerbSlot->SetVerticalAlignment(VAlign_Center);
	}
}

void UMurimReticlePromptWidget::ApplyThemeStyles()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	if (PromptFrameBorder)
	{
		PromptFrameBorder->SetBrush(Helper->MakeNineSliceBrush(
		    Theme.InteractPromptFramePath, Theme.InteractPromptMargin, Theme.PanelSlate, Theme.BronzeGold, 1.5f));
	}
	if (KeycapBadgeBorder)
	{
		KeycapBadgeBorder->SetBrush(Helper->MakeNineSliceBrush(Theme.KeycapBadgePath, Theme.KeycapBadgeMargin,
		                                                       Theme.PressedInk, Theme.BronzeGoldHighlight, 1.5f));
	}
	if (PromptVerbText)
	{
		PromptVerbText->SetColorAndOpacity(FSlateColor(Theme.BrightIvoryHighlight));
	}
	bVisualStateInitialized = false;
	RefreshVisualState();
}

void UMurimReticlePromptWidget::NativeConstruct()
{
	Super::NativeConstruct();
	SyncFromWorld();
}

void UMurimReticlePromptWidget::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	SyncFromWorld();
}

void UMurimReticlePromptWidget::SetGhostCamera(AMurimGhostCamera* InGhostCamera)
{
	CachedGhostCamera = InGhostCamera;
	SyncFromWorld();
}

void UMurimReticlePromptWidget::SetDoorTargetInfo(const FMurimDoorTargetInfo& TargetInfo)
{
	const bool bVisualChanged = !bVisualStateInitialized || CurrentTargetInfo.bHasTarget != TargetInfo.bHasTarget ||
	                            CurrentTargetInfo.PromptVerb != TargetInfo.PromptVerb;
	CurrentTargetInfo = TargetInfo;
	if (bVisualChanged)
	{
		RefreshVisualState();
	}
}

void UMurimReticlePromptWidget::SyncFromWorld()
{
	const UWorld* HeroWorld = GetWorld();
	const AMurimGameMode* HeroMode = HeroWorld ? HeroWorld->GetAuthGameMode<AMurimGameMode>() : nullptr;
	const bool bHeroNow = HeroMode && HeroMode->IsHeroActive();
	if (bHeroNow != bHeroView)
	{
		bHeroView = bHeroNow;
		bVisualStateInitialized = false;
	}
	if (bHeroNow)
	{
		SetDoorTargetInfo(HeroMode->GetHero()->GetDoorTargetInfo());
		return;
	}
	if (!CachedGhostCamera.IsValid())
	{
		if (UWorld* World = GetWorld())
		{
			if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
			{
				CachedGhostCamera = GM->GetGhostCamera();
			}
		}
	}
	if (const AMurimGhostCamera* GhostCamera = CachedGhostCamera.Get())
	{
		SetDoorTargetInfo(GhostCamera->GetDoorTargetInfo());
	}
	else if (!bVisualStateInitialized)
	{
		RefreshVisualState();
	}
}

void UMurimReticlePromptWidget::RefreshVisualState()
{
	UMurimUIStyleHelper* Helper = GetStyleHelper();
	const FMurimUIThemeConfig& Theme = Helper->GetTheme();
	const bool bTarget = CurrentTargetInfo.bHasTarget;
	const bool bShowMark = bTarget || !bHeroView; // The hero aims at nothing yet, so an idle mark would only cover the street
	const FString& TexPath = bTarget ? Theme.ReticleTargetPath : Theme.ReticleIdlePath;
	const bool bHasTex = Helper->ResolveTexture(TexPath) != nullptr;
	const FLinearColor IdleTint =
	    FLinearColor(Theme.BrightIvoryHighlight.R, Theme.BrightIvoryHighlight.G, Theme.BrightIvoryHighlight.B, 1.0f);

	ShowReticleHalo(WidgetTree, bShowMark); // The ring only backs the mark, so it comes and goes with it
	if (ReticleImage)
	{
		ReticleImage->SetBrush(
		    Helper->MakeImageBrush(TexPath, FVector2D(36.0, 36.0), bTarget ? Theme.BronzeGoldHighlight : IdleTint));
		ReticleImage->SetVisibility(ShownOrCollapsed(bHasTex && bShowMark));
	}
	if (ReticleFallbackSymbol)
	{
		ReticleFallbackSymbol->SetText(FText::FromString(bTarget ? TEXT("[\u25C6]") : TEXT("\u25C7")));
		ReticleFallbackSymbol->SetColorAndOpacity(FSlateColor(bTarget ? Theme.BronzeGoldHighlight : IdleTint));
		ReticleFallbackSymbol->SetVisibility(ShownOrCollapsed(!bHasTex && bShowMark));
	}
	if (PromptFrameBorder)
	{
		PromptFrameBorder->SetVisibility(ShownOrCollapsed(bTarget));
	}
	if (PromptVerbText)
	{
		const FString Verb = CurrentTargetInfo.PromptVerb.IsEmpty() ? TEXT("Open Door") : CurrentTargetInfo.PromptVerb;
		PromptVerbText->SetText(FText::FromString(Verb));
	}
	bVisualStateInitialized = true;
}

FString UMurimReticlePromptWidget::GetPromptText() const
{
	if (!CurrentTargetInfo.bHasTarget)
	{
		return FString();
	}
	const FString Verb = CurrentTargetInfo.PromptVerb.IsEmpty() ? TEXT("Open Door") : CurrentTargetInfo.PromptVerb;
	return FString::Printf(TEXT("[E] %s"), *Verb);
}

FString UMurimReticlePromptWidget::GetReticleTexturePath() const
{
	const FMurimUIThemeConfig& Theme = const_cast<UMurimReticlePromptWidget*>(this)->GetStyleHelper()->GetTheme();
	return CurrentTargetInfo.bHasTarget ? Theme.ReticleTargetPath : Theme.ReticleIdlePath;
}
