#include "MurimLandscapeImportLibrary.h"

#include "Core/MurimCollisionChannels.h"
#include "Engine/World.h"
#include "FileHelpers.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "Landscape.h"
#include "LandscapeEditTypes.h"
#include "LandscapeInfo.h"
#include "LandscapeLayerInfoObject.h"
#include "LandscapeProxy.h"
#include "LandscapeStreamingProxy.h"
#include "LandscapeSubsystem.h"
#include "LandscapeUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "UObject/Package.h"

DEFINE_LOG_CATEGORY_STATIC(LogMurimLandscapeImport, Log, All);

namespace
{
struct FLandscapeImportSpec
{
	FString ActorLabel;
	int32 ExpectedRes = 1009;
	int32 Subsections = 2;
	int32 SectionQuads = 63;
	int32 ProxyGridSize = 4;
	double SpacingCm = 100.0;
	double HalfExtentCm = 50400.0;
	TArray<FString> PreferredLayerOrder;
};

struct FTargetLayerBinding
{
	FName Name;
	ULandscapeLayerInfoObject* InfoObj = nullptr;
	FString SourcePath;
};

struct FLandscapeImportPayload
{
	FString HeightmapPng;
	FString MaterialPath;
	FName ProfileFName;
	TArray<uint16> HeightData;
	TArray<FLandscapeImportLayerInfo> ImportLayers;
	TArray<FTargetLayerBinding> LayerBindings;
	TArray<UPackage*> PackagesToSave;
};

bool LoadPngImageWrapper(const FString& FilePath, int32 ExpectedRes, TSharedPtr<IImageWrapper>& OutWrapper)
{
	TArray<uint8> FileBytes;
	if (!FFileHelper::LoadFileToArray(FileBytes, *FilePath) || FileBytes.IsEmpty())
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to read PNG file: %s"), *FPaths::GetCleanFilename(FilePath));
		return false;
	}
	IImageWrapperModule& ImageWrapperModule =
	    FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	OutWrapper = ImageWrapperModule.CreateImageWrapper(EImageFormat::PNG);
	if (!OutWrapper.IsValid() || !OutWrapper->SetCompressed(FileBytes.GetData(), FileBytes.Num()))
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to decompress PNG header: %s"), *FPaths::GetCleanFilename(FilePath));
		return false;
	}
	if (OutWrapper->GetWidth() != ExpectedRes || OutWrapper->GetHeight() != ExpectedRes)
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("Invalid dimensions in %s (expected %d)"),
		       *FPaths::GetCleanFilename(FilePath), ExpectedRes);
		return false;
	}
	return true;
}

bool LoadHeightmap16Bit(const FString& FilePath, int32 ExpectedRes, TArray<uint16>& OutHeights)
{
	TSharedPtr<IImageWrapper> Wrapper;
	if (!LoadPngImageWrapper(FilePath, ExpectedRes, Wrapper) || Wrapper->GetBitDepth() != 16)
	{
		return false;
	}
	TArray<uint8> RawBytes;
	if (!Wrapper->GetRaw(ERGBFormat::Gray, 16, RawBytes))
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to decode 16-bit grayscale heightmap: %s"), *FPaths::GetCleanFilename(FilePath));
		return false;
	}
	const int32 PixelCount = ExpectedRes * ExpectedRes;
	if (RawBytes.Num() != PixelCount * 2)
	{
		return false;
	}
	OutHeights.SetNumUninitialized(PixelCount);
	FMemory::Memcpy(OutHeights.GetData(), RawBytes.GetData(), RawBytes.Num());
	return true;
}

bool LoadWeightMask8Bit(const FString& FilePath, int32 ExpectedRes, TArray<uint8>& OutWeights)
{
	TSharedPtr<IImageWrapper> Wrapper;
	if (!LoadPngImageWrapper(FilePath, ExpectedRes, Wrapper))
	{
		return false;
	}
	TArray<uint8> RawBytes;
	if (!Wrapper->GetRaw(ERGBFormat::Gray, 8, RawBytes))
	{
		return false;
	}
	if (RawBytes.Num() != ExpectedRes * ExpectedRes)
	{
		return false;
	}
	OutWeights = MoveTemp(RawBytes);
	return true;
}

UMaterialInterface* LoadLandscapeMaterial(const FString& MaterialPath)
{
	if (MaterialPath.IsEmpty())
	{
		return nullptr;
	}
	FString ObjectPath = MaterialPath;
	if (!ObjectPath.Contains(TEXT(".")))
	{
		ObjectPath = FString::Printf(TEXT("%s.%s"), *ObjectPath, *FPackageName::GetLongPackageAssetName(ObjectPath));
	}
	return LoadObject<UMaterialInterface>(nullptr, *ObjectPath);
}

ULandscapeLayerInfoObject* CreateLayerInfoAsset(UWorld* World, const FName LayerName, TArray<UPackage*>& OutPackagesToSave)
{
	const FString WorldPkgName = World && World->GetPackage() ? World->GetPackage()->GetName() : FString();
	const bool bPersistentMap = WorldPkgName.StartsWith(TEXT("/Game/"));
	const FString TargetDir = bPersistentMap
	    ? FString::Printf(TEXT("%s/Layers"), *WorldPkgName)
	    : TEXT("/Temp/MurimLandscapeLayers");
	const FString AssetName = FString::Printf(TEXT("LI_%s"), *LayerName.ToString());
	const FString FullPkgName = TargetDir / AssetName;

	ULandscapeLayerInfoObject* LayerInfo = FPackageName::DoesPackageExist(FullPkgName)
	    ? LoadObject<ULandscapeLayerInfoObject>(nullptr, *FString::Printf(TEXT("%s.%s"), *FullPkgName, *AssetName))
	    : nullptr;
	if (!LayerInfo)
	{
		LayerInfo = UE::Landscape::CreateTargetLayerInfo(LayerName, TargetDir, AssetName);
	}
	if (LayerInfo)
	{
		LayerInfo->SetLayerName(LayerName, false);
		LayerInfo->SetBlendMethod(ELandscapeTargetLayerBlendMethod::FinalWeightBlending, false);
		if (bPersistentMap && LayerInfo->GetOutermost())
		{
			OutPackagesToSave.AddUnique(LayerInfo->GetOutermost());
		}
	}
	return LayerInfo;
}

bool BuildImportLayers(
	UWorld* World,
	const FLandscapeImportSpec& Spec,
	const TMap<FString, FString>& LayerMaskMap,
	FLandscapeImportPayload& Payload)
{
	TArray<FString> OrderedNames;
	for (const FString& Preferred : Spec.PreferredLayerOrder)
	{
		if (LayerMaskMap.Contains(Preferred))
		{
			OrderedNames.Add(Preferred);
		}
	}
	for (const TPair<FString, FString>& Pair : LayerMaskMap)
	{
		OrderedNames.AddUnique(Pair.Key);
	}

	for (const FString& NameStr : OrderedNames)
	{
		const FString* MaskPathPtr = LayerMaskMap.Find(NameStr);
		if (!MaskPathPtr || MaskPathPtr->IsEmpty())
		{
			continue;
		}
		TArray<uint8> Weights;
		if (!LoadWeightMask8Bit(*MaskPathPtr, Spec.ExpectedRes, Weights))
		{
			return false;
		}
		const FName LayerName(*NameStr);
		ULandscapeLayerInfoObject* LayerInfo = CreateLayerInfoAsset(World, LayerName, Payload.PackagesToSave);
		if (!LayerInfo)
		{
			return false;
		}
		FLandscapeImportLayerInfo Info;
		Info.LayerName = LayerName;
		Info.LayerInfo = LayerInfo;
		Info.LayerData = MoveTemp(Weights);
		Info.SourceFilePath = *MaskPathPtr;
		Payload.ImportLayers.Add(MoveTemp(Info));
		Payload.LayerBindings.Add({LayerName, LayerInfo, *MaskPathPtr});
	}
	return true;
}

void FinalizeLandscapeInfoAndProxies(
	UWorld* World,
	ALandscape* Landscape,
	const FLandscapeImportSpec& Spec,
	const TArray<FTargetLayerBinding>& Bindings,
	const FName ProfileName)
{
	ULandscapeInfo* LandscapeInfo = Landscape ? Landscape->GetLandscapeInfo() : nullptr;
	if (!LandscapeInfo)
	{
		return;
	}
	LandscapeInfo->UpdateLayerInfoMap(Landscape);
	for (const FTargetLayerBinding& Binding : Bindings)
	{
		Landscape->AddTargetLayer(Binding.Name, FLandscapeTargetLayerSettings(Binding.InfoObj, Binding.SourcePath));
		const int32 InfoIdx = LandscapeInfo->GetLayerInfoIndex(Binding.Name);
		if (InfoIdx != INDEX_NONE)
		{
			LandscapeInfo->Layers[InfoIdx].LayerInfoObj = Binding.InfoObj;
		}
	}
	if (ULandscapeSubsystem* LandscapeSubsystem = World->GetSubsystem<ULandscapeSubsystem>())
	{
		if (LandscapeSubsystem->IsGridBased())
		{
			LandscapeSubsystem->ChangeGridSize(LandscapeInfo, Spec.ProxyGridSize);
		}
	}
	LandscapeInfo->ForEachLandscapeProxy([ProfileName](ALandscapeProxy* Proxy)
	{
		if (Proxy)
		{
			Proxy->BodyInstance.SetCollisionProfileName(ProfileName);
			Proxy->CollisionMipLevel = 0;
			Proxy->SimpleCollisionMipLevel = 0;
			Proxy->RecreateCollisionComponents();
			Proxy->UpdateAllComponentMaterialInstances();
		}
		return true;
	});
	LandscapeInfo->ForceLayersFullUpdate();
}

void ConfigureLandscapePropertiesAndImport(
	ALandscape* Landscape,
	const FLandscapeImportSpec& Spec,
	FLandscapeImportPayload& Payload)
{
	Landscape->SetActorLabel(*Spec.ActorLabel);
	Landscape->SetActorRelativeScale3D(FVector(Spec.SpacingCm, Spec.SpacingCm, Spec.SpacingCm));
	Landscape->LandscapeMaterial = LoadLandscapeMaterial(Payload.MaterialPath);
	Landscape->BodyInstance.SetCollisionProfileName(Payload.ProfileFName);
	Landscape->CollisionMipLevel = 0;
	Landscape->SimpleCollisionMipLevel = 0;
	Landscape->StaticLightingLOD = 1;

	TMap<FGuid, TArray<uint16>> HeightDataPerLayers;
	HeightDataPerLayers.Add(FGuid(), MoveTemp(Payload.HeightData));
	TMap<FGuid, TArray<FLandscapeImportLayerInfo>> MaterialLayerDataPerLayers;
	MaterialLayerDataPerLayers.Add(FGuid(), MoveTemp(Payload.ImportLayers));

	Landscape->Import(
	    FGuid::NewGuid(), 0, 0, Spec.ExpectedRes - 1, Spec.ExpectedRes - 1,
	    Spec.Subsections, Spec.SectionQuads, HeightDataPerLayers, *Payload.HeightmapPng,
	    MaterialLayerDataPerLayers, ELandscapeImportAlphamapType::Additive, TArrayView<const FLandscapeLayer>());
}

ALandscape* ImportLandscapeWithSpec(
	UWorld* World,
	const FLandscapeImportSpec& Spec,
	const TMap<FString, FString>& LayerMaskMap,
	FLandscapeImportPayload& Payload)
{
	if (!World)
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("%s requires a valid UWorld."), *Spec.ActorLabel);
		return nullptr;
	}

	if (!LoadHeightmap16Bit(Payload.HeightmapPng, Spec.ExpectedRes, Payload.HeightData) ||
	    !BuildImportLayers(World, Spec, LayerMaskMap, Payload))
	{
		return nullptr;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ALandscape* Landscape = World->SpawnActor<ALandscape>(
	    FVector(-Spec.HalfExtentCm, -Spec.HalfExtentCm, 0.0), FRotator::ZeroRotator, SpawnParams);
	if (!Landscape)
	{
		return nullptr;
	}

	ConfigureLandscapePropertiesAndImport(Landscape, Spec, Payload);
	FinalizeLandscapeInfoAndProxies(World, Landscape, Spec, Payload.LayerBindings, Payload.ProfileFName);
	if (!Payload.PackagesToSave.IsEmpty())
	{
		UEditorLoadingAndSavingUtils::SavePackages(Payload.PackagesToSave, /*bOnlyDirty=*/false);
	}
	return Landscape;
}
} // namespace

ALandscape* UMurimLandscapeImportLibrary::ImportHomeValleyLandscape(
	UWorld* World,
	const FString& HeightmapPng,
	const TMap<FString, FString>& LayerMaskMap,
	const FString& MaterialPath,
	const FString& CollisionProfileName)
{
	FLandscapeImportSpec Spec;
	Spec.ActorLabel = TEXT("L_HomeValley_Landscape");
	Spec.ExpectedRes = 2521;
	Spec.Subsections = 2;
	Spec.SectionQuads = 63;
	Spec.ProxyGridSize = 4;
	Spec.SpacingCm = 100.0;
	Spec.HalfExtentCm = 126000.0;
	Spec.PreferredLayerOrder = {TEXT("Meadow"), TEXT("Bench"), TEXT("Rock"), TEXT("Woodland"), TEXT("Streambed")};

	FLandscapeImportPayload Payload;
	Payload.HeightmapPng = HeightmapPng;
	Payload.MaterialPath = MaterialPath;
	Payload.ProfileFName = CollisionProfileName.IsEmpty()
	    ? MurimCollisionProfiles::GetTerrainProfileName()
	    : FName(*CollisionProfileName);
	return ImportLandscapeWithSpec(World, Spec, LayerMaskMap, Payload);
}

ALandscape* UMurimLandscapeImportLibrary::ImportShuangjinLandscape(
	UWorld* World,
	const FString& HeightmapPng,
	const TMap<FString, FString>& LayerMaskMap,
	const FString& MaterialPath,
	const FString& CollisionProfileName)
{
	FLandscapeImportSpec Spec;
	Spec.ActorLabel = TEXT("L_Shuangjin_Landscape");
	Spec.ExpectedRes = 1009;
	Spec.Subsections = 2;
	Spec.SectionQuads = 63;
	Spec.ProxyGridSize = 4;
	Spec.SpacingCm = 100.0;
	Spec.HalfExtentCm = 50400.0;
	Spec.PreferredLayerOrder = {
	    TEXT("WharfTimber"), TEXT("CanalFlagstone"), TEXT("HillStone"),
	    TEXT("TerraceEarth"), TEXT("ShrineMoss"), TEXT("CoastalSand")};

	FLandscapeImportPayload Payload;
	Payload.HeightmapPng = HeightmapPng;
	Payload.MaterialPath = MaterialPath;
	Payload.ProfileFName = CollisionProfileName.IsEmpty()
	    ? MurimCollisionProfiles::GetTerrainProfileName()
	    : FName(*CollisionProfileName);
	return ImportLandscapeWithSpec(World, Spec, LayerMaskMap, Payload);
}
