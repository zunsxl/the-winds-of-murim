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
	constexpr int32 ExpectedLandscapeRes = 2521;
	constexpr int32 ExpectedSubsections = 2;
	constexpr int32 ExpectedSectionQuads = 63;
	constexpr int32 ExpectedProxyGridSize = 4; // 20x20 components / 4 = 5x5 proxies
	constexpr double LandscapeSpacingCm = 100.0;
	constexpr double LandscapeHalfExtentCm = 126000.0;

	struct FTargetLayerBinding
	{
		FName Name;
		ULandscapeLayerInfoObject* InfoObj = nullptr;
		FString SourcePath;
	};

	bool LoadPngImageWrapper(const FString& FilePath, TSharedPtr<IImageWrapper>& OutWrapper)
	{
		TArray<uint8> FileBytes;
		if (!FFileHelper::LoadFileToArray(FileBytes, *FilePath) || FileBytes.IsEmpty())
		{
			UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to read PNG file: %s"), *FPaths::GetCleanFilename(FilePath));
			return false;
		}
		IImageWrapperModule& ImageWrapperModule = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
		OutWrapper = ImageWrapperModule.CreateImageWrapper(EImageFormat::PNG);
		if (!OutWrapper.IsValid() || !OutWrapper->SetCompressed(FileBytes.GetData(), FileBytes.Num()))
		{
			UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to decompress PNG header: %s"), *FPaths::GetCleanFilename(FilePath));
			return false;
		}
		if (OutWrapper->GetWidth() != ExpectedLandscapeRes || OutWrapper->GetHeight() != ExpectedLandscapeRes)
		{
			UE_LOG(LogMurimLandscapeImport, Error, TEXT("Invalid dimensions in %s"), *FPaths::GetCleanFilename(FilePath));
			return false;
		}
		return true;
	}

	bool LoadHeightmap16Bit(const FString& FilePath, TArray<uint16>& OutHeights)
	{
		TSharedPtr<IImageWrapper> Wrapper;
		if (!LoadPngImageWrapper(FilePath, Wrapper) || Wrapper->GetBitDepth() != 16)
		{
			return false;
		}
		TArray<uint8> RawBytes;
		if (!Wrapper->GetRaw(ERGBFormat::Gray, 16, RawBytes))
		{
			UE_LOG(LogMurimLandscapeImport, Error, TEXT("Failed to decode 16-bit grayscale heightmap: %s"), *FPaths::GetCleanFilename(FilePath));
			return false;
		}
		const int32 PixelCount = ExpectedLandscapeRes * ExpectedLandscapeRes;
		if (RawBytes.Num() != PixelCount * 2)
		{
			return false;
		}
		OutHeights.SetNumUninitialized(PixelCount);
		FMemory::Memcpy(OutHeights.GetData(), RawBytes.GetData(), RawBytes.Num());
		return true;
	}

	bool LoadWeightMask8Bit(const FString& FilePath, TArray<uint8>& OutWeights)
	{
		TSharedPtr<IImageWrapper> Wrapper;
		if (!LoadPngImageWrapper(FilePath, Wrapper))
		{
			return false;
		}
		TArray<uint8> RawBytes;
		if (!Wrapper->GetRaw(ERGBFormat::Gray, 8, RawBytes))
		{
			return false;
		}
		if (RawBytes.Num() != ExpectedLandscapeRes * ExpectedLandscapeRes)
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
		const TMap<FString, FString>& LayerMaskMap,
		TArray<FLandscapeImportLayerInfo>& OutImportLayers,
		TArray<FTargetLayerBinding>& OutBindings,
		TArray<UPackage*>& OutPackagesToSave)
	{
		const TCHAR* ExpectedOrder[5] = {TEXT("Meadow"), TEXT("Bench"), TEXT("Rock"), TEXT("Woodland"), TEXT("Streambed")};
		TArray<FString> OrderedNames;
		for (const TCHAR* DefaultName : ExpectedOrder)
		{
			if (LayerMaskMap.Contains(DefaultName))
			{
				OrderedNames.Add(DefaultName);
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
			if (!LoadWeightMask8Bit(*MaskPathPtr, Weights))
			{
				return false;
			}
			const FName LayerName(*NameStr);
			ULandscapeLayerInfoObject* LayerInfo = CreateLayerInfoAsset(World, LayerName, OutPackagesToSave);
			if (!LayerInfo)
			{
				return false;
			}
			FLandscapeImportLayerInfo Info;
			Info.LayerName = LayerName;
			Info.LayerInfo = LayerInfo;
			Info.LayerData = MoveTemp(Weights);
			Info.SourceFilePath = *MaskPathPtr;
			OutImportLayers.Add(MoveTemp(Info));
			OutBindings.Add({LayerName, LayerInfo, *MaskPathPtr});
		}
		return true;
	}

	void FinalizeLandscapeInfoAndProxies(
		UWorld* World,
		ALandscape* Landscape,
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
				LandscapeSubsystem->ChangeGridSize(LandscapeInfo, ExpectedProxyGridSize);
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

	struct FLandscapeImportPayload
	{
		FString HeightmapPng;
		FString MaterialPath;
		FName ProfileFName;
		TArray<uint16> HeightData;
		TArray<FLandscapeImportLayerInfo> ImportLayers;
	};

	void ConfigureLandscapePropertiesAndImport(ALandscape* Landscape, FLandscapeImportPayload& Payload)
	{
		Landscape->SetActorLabel(TEXT("L_HomeValley_Landscape"));
		Landscape->SetActorRelativeScale3D(FVector(LandscapeSpacingCm, LandscapeSpacingCm, LandscapeSpacingCm));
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
			FGuid::NewGuid(), 0, 0, ExpectedLandscapeRes - 1, ExpectedLandscapeRes - 1,
			ExpectedSubsections, ExpectedSectionQuads, HeightDataPerLayers, *Payload.HeightmapPng,
			MaterialLayerDataPerLayers, ELandscapeImportAlphamapType::Additive, TArrayView<const FLandscapeLayer>());
	}
}

ALandscape* UMurimLandscapeImportLibrary::ImportHomeValleyLandscape(
	UWorld* World,
	const FString& HeightmapPng,
	const TMap<FString, FString>& LayerMaskMap,
	const FString& MaterialPath,
	const FString& CollisionProfileName)
{
	if (!World)
	{
		UE_LOG(LogMurimLandscapeImport, Error, TEXT("ImportHomeValleyLandscape requires a valid UWorld."));
		return nullptr;
	}

	FLandscapeImportPayload Payload;
	Payload.HeightmapPng = HeightmapPng;
	Payload.MaterialPath = MaterialPath;
	Payload.ProfileFName = CollisionProfileName.IsEmpty()
		? MurimCollisionProfiles::GetTerrainProfileName()
		: FName(*CollisionProfileName);
	TArray<FTargetLayerBinding> LayerBindings;
	TArray<UPackage*> PackagesToSave;
	if (!LoadHeightmap16Bit(HeightmapPng, Payload.HeightData)
		|| !BuildImportLayers(World, LayerMaskMap, Payload.ImportLayers, LayerBindings, PackagesToSave))
	{
		return nullptr;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ALandscape* Landscape = World->SpawnActor<ALandscape>(
		FVector(-LandscapeHalfExtentCm, -LandscapeHalfExtentCm, 0.0),
		FRotator::ZeroRotator,
		SpawnParams);
	if (!Landscape)
	{
		return nullptr;
	}

	ConfigureLandscapePropertiesAndImport(Landscape, Payload);
	FinalizeLandscapeInfoAndProxies(World, Landscape, LayerBindings, Payload.ProfileFName);
	if (!PackagesToSave.IsEmpty())
	{
		UEditorLoadingAndSavingUtils::SavePackages(PackagesToSave, /*bOnlyDirty=*/false);
	}
	return Landscape;
}
