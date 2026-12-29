#include "MurimVfxBuilderLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Core/MurimConstants.h"
#include "EdGraphSchema_Niagara.h"
#include "Editor.h"
#include "FileHelpers.h"
#include "Misc/PackageName.h"
#include "NiagaraDataInterfaceArrayFloat.h"
#include "NiagaraDataInterfaceArrayInt.h"
#include "NiagaraDataInterfaceParticleRead.h"
#include "NiagaraEditorSettings.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraExternalSystemEditorUtilities.h"
#include "NiagaraGraph.h"
#include "NiagaraNodeCustomHlsl.h"
#include "NiagaraNodeInput.h"
#include "NiagaraNodeOutput.h"
#include "NiagaraNodeWithDynamicPins.h"
#include "NiagaraRibbonRendererProperties.h"
#include "NiagaraScript.h"
#include "NiagaraScriptSource.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemFactoryNew.h"
#include "NiagaraTypes.h"
#include "UObject/Package.h"
#include "UObject/StrongObjectPtr.h"

DEFINE_LOG_CATEGORY_STATIC(LogMurimVfxBuilder, Log, All);

namespace
{
enum class EMurimWeatherVfxKind : uint8
{
	Invalid = 0,
	Mist,
	RainWithRipples,
	RainOnly,
	Snow,
	AutumnLeaves2x2SubUV,
	BlossomPetals2x2SubUV,
	SunlitMotes,
	Fireflies,
	WindGustStreaks,
	HearthFlame,
	BeaconFlame,
	SJ_Floaters,
	SJ_Chimney,
	SJ_Cooking,
	SJ_Incense,
	SJ_Dust,
	SJ_Drip,
	SJ_Drain,
	SJ_Splash
};

struct FEmitterRecipe
{
	FName EmitterName;
	float SpawnRate = 100.0f;
	float LifetimeMin = 1.0f;
	float LifetimeMax = 1.5f;
	FVector2f SpriteSize = FVector2f(20.0f, 20.0f);
	FVector3f BoxSize = FVector3f(3600.0f, 3600.0f, 300.0f);
	FVector3f BoxOffset = FVector3f::ZeroVector;
	FVector3f BaseVelocity = FVector3f(0.0f, 0.0f, -200.0f);
	float WindScale = 200.0f;
	float WindDrag = 0.0f;
	float CurlStrength = 0.0f;
	float CurlFrequency = 0.5f;
	FLinearColor BaseColor = FLinearColor::White;
	ENiagaraSpriteAlignment Alignment = ENiagaraSpriteAlignment::Unaligned;
	ENiagaraSpriteFacingMode FacingMode = ENiagaraSpriteFacingMode::FaceCamera;
	FVector2D SubImageSize = FVector2D(1.0, 1.0);
	bool bHorizontalFlat = false;
	bool bCurlBankedFacing = false;
	bool bEnableSubUV = false;
	bool bRandomizeSubUV = false;
	bool bSnapToLandscape = false;
	float LandscapeHeightOffset = 4.0f;
	bool bExpandSize = false;
	bool bUseRibbonRenderer = false;
	bool bUseGpuSim = true;
	float RibbonWidth = 22.0f;
	int32 MaxParticles = 1000;
};

EMurimWeatherVfxKind ParseVfxKind(const FString& SystemKind)
{
	struct FKindEntry
	{
		const TCHAR* Name;
		EMurimWeatherVfxKind Kind;
	};
	static constexpr FKindEntry KindTable[] = {
	    {TEXT("Mist"), EMurimWeatherVfxKind::Mist},
	    {TEXT("RainWithRipples"), EMurimWeatherVfxKind::RainWithRipples},
	    {TEXT("RainOnly"), EMurimWeatherVfxKind::RainOnly},
	    {TEXT("Snow"), EMurimWeatherVfxKind::Snow},
	    {TEXT("AutumnLeaves2x2SubUV"), EMurimWeatherVfxKind::AutumnLeaves2x2SubUV},
	    {TEXT("BlossomPetals2x2SubUV"), EMurimWeatherVfxKind::BlossomPetals2x2SubUV},
	    {TEXT("SunlitMotes"), EMurimWeatherVfxKind::SunlitMotes},
	    {TEXT("Fireflies"), EMurimWeatherVfxKind::Fireflies},
	    {TEXT("WindGustStreaks"), EMurimWeatherVfxKind::WindGustStreaks},
	    {TEXT("HearthFlame"), EMurimWeatherVfxKind::HearthFlame},
	    {TEXT("BeaconFlame"), EMurimWeatherVfxKind::BeaconFlame},
	    {TEXT("SJ_Floaters"), EMurimWeatherVfxKind::SJ_Floaters},
	    {TEXT("SJ_Chimney"), EMurimWeatherVfxKind::SJ_Chimney},
	    {TEXT("SJ_Cooking"), EMurimWeatherVfxKind::SJ_Cooking},
	    {TEXT("SJ_Incense"), EMurimWeatherVfxKind::SJ_Incense},
	    {TEXT("SJ_Dust"), EMurimWeatherVfxKind::SJ_Dust},
	    {TEXT("SJ_Drip"), EMurimWeatherVfxKind::SJ_Drip},
	    {TEXT("SJ_Drain"), EMurimWeatherVfxKind::SJ_Drain},
	    {TEXT("SJ_Splash"), EMurimWeatherVfxKind::SJ_Splash},
	};
	for (const FKindEntry& Entry : KindTable)
	{
		if (SystemKind.Equals(Entry.Name, ESearchCase::IgnoreCase))
		{
			return Entry.Kind;
		}
	}
	return EMurimWeatherVfxKind::Invalid;
}

UNiagaraSystem* CreateFreshSystemPackage(const FString& PackagePath, FString& OutPkgName)
{
	if (PackagePath.StartsWith(TEXT("/Temp/")))
	{
		OutPkgName = PackagePath;
		const FName ObjName = MakeUniqueObjectName(GetTransientPackage(), UNiagaraSystem::StaticClass(),
		                                           FName(*FPackageName::GetShortName(PackagePath)));
		UNiagaraSystem* TransientSystem = NewObject<UNiagaraSystem>(GetTransientPackage(), ObjName, RF_Transient);
		if (TransientSystem)
		{
			UNiagaraSystemFactoryNew::InitializeSystem(TransientSystem, true);
		}
		return TransientSystem;
	}
	OutPkgName = FPackageName::ObjectPathToPackageName(PackagePath);
	if (!FPackageName::IsValidLongPackageName(OutPkgName))
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Invalid long package name '%s'."), *OutPkgName);
		return nullptr;
	}
	const FString AssetName = FPackageName::GetLongPackageAssetName(OutPkgName);
	if (FPackageName::DoesPackageExist(OutPkgName))
	{
		LoadPackage(nullptr, *OutPkgName, LOAD_Quiet | LOAD_NoWarn);
	}
	UPackage* Package = CreatePackage(*OutPkgName);
	if (!Package)
	{
		return nullptr;
	}
	if (UObject* Existing = StaticFindObjectFast(UObject::StaticClass(), Package, FName(*AssetName)))
	{
		Existing->Rename(nullptr, GetTransientPackage(), REN_DontCreateRedirectors | REN_NonTransactional);
		Existing->ClearFlags(RF_Public | RF_Standalone);
	}
	UNiagaraSystem* System = NewObject<UNiagaraSystem>(Package, FName(*AssetName), RF_Public | RF_Standalone);
	if (System)
	{
		UNiagaraSystemFactoryNew::InitializeSystem(System, true);
		Package->SetAssetAccessSpecifier(EAssetAccessSpecifier::Public);
		FAssetRegistryModule::AssetCreated(System);
	}
	return System;
}

void AddFloatUserParameter(UNiagaraSystem* System, FName Name, float DefaultValue, FNiagaraExternalEditContext& Context)
{
	FNiagaraExt_UserVariable Var;
	Var.Name = Name;
	Var.Type = FNiagaraTypeDefinition::GetFloatDef();
	Var.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(DefaultValue));
	UNiagaraExternalEditUtilities::AddUserVariable(System, Var, Context);
}

void AddVec3UserParameter(UNiagaraSystem* System, FName Name, const FVector3f& DefaultValue,
                          FNiagaraExternalEditContext& Context)
{
	FNiagaraExt_UserVariable Var;
	Var.Name = Name;
	Var.Type = FNiagaraTypeDefinition::GetVec3Def();
	Var.DefaultValue.InitializeAs(FNiagaraTypeDefinition::GetVec3Struct(),
	                              reinterpret_cast<const uint8*>(&DefaultValue));
	UNiagaraExternalEditUtilities::AddUserVariable(System, Var, Context);
}

template <typename TArrayInterface>
TArrayInterface* FindArrayUserParameter(UNiagaraSystem* System, FName Name)
{
	const FNiagaraVariable Var(FNiagaraTypeDefinition(TArrayInterface::StaticClass()), Name);
	return Cast<TArrayInterface>(System->GetExposedParameters().GetDataInterface(Var));
}

template <typename TArrayInterface>
TArrayInterface* AddArrayUserParameter(UNiagaraSystem* System, FName Name)
{
	const FNiagaraVariable Var(FNiagaraTypeDefinition(TArrayInterface::StaticClass()), Name);
	System->GetExposedParameters().AddParameter(Var, true, true);
	return FindArrayUserParameter<TArrayInterface>(System, Name);
}

void RegisterMurimUserParameters(UNiagaraSystem* System, FNiagaraExternalEditContext& Context)
{
	AddFloatUserParameter(System, MurimNiagaraParams::SpawnRateScale, 1.0f, Context);
	AddFloatUserParameter(System, MurimNiagaraParams::SimulationSpeed, 1.0f, Context);
	AddVec3UserParameter(System, MurimNiagaraParams::WindVector, FVector3f(0.25f, 0.14f, 0.0f), Context);
	AddFloatUserParameter(System, MurimNiagaraParams::UrbanLightWeight, 0.0f, Context);
	// Unbounded (0,0,0) until explicitly configured with User.SourceCenter + User.SourceExtent.
	AddVec3UserParameter(System, MurimNiagaraParams::SourceCenter, FVector3f::ZeroVector, Context);
	AddVec3UserParameter(System, MurimNiagaraParams::SourceExtent, FVector3f::ZeroVector, Context);

	// CPU+GPU 8 m indexed shelter grid arrays (empty by default -> exposed outside Shuangjin).
	if (auto* Boxes = AddArrayUserParameter<UNiagaraDataInterfaceArrayFloat4>(System,
	                                                                          MurimNiagaraParams::ShelterRoofBoxes))
	{
		Boxes->FloatData.Reset();
	}
	for (const FName GridName : {MurimNiagaraParams::ShelterCells, MurimNiagaraParams::ShelterIndices})
	{
		if (auto* Grid = AddArrayUserParameter<UNiagaraDataInterfaceArrayInt32>(System, GridName))
		{
			Grid->IntData.Reset();
		}
	}

	// GPU multi-source site positions & extents for district-batched SJ_* emitters (<= 48 batches, 180+ sites).
	if (auto* Locations = AddArrayUserParameter<UNiagaraDataInterfaceArrayPosition>(
	        System, MurimNiagaraParams::SourceLocations))
	{
		Locations->PositionData.Reset();
	}
	if (auto* Extents =
	        AddArrayUserParameter<UNiagaraDataInterfaceArrayFloat3>(System, MurimNiagaraParams::SourceExtents))
	{
		Extents->InternalFloatData.Reset();
	}
}

UNiagaraEmitter* LoadTemplateEmitter(const TCHAR* AssetPath)
{
	return LoadObject<UNiagaraEmitter>(nullptr, AssetPath);
}

UNiagaraEmitter* LoadMinimalTemplateEmitter()
{
	const FSoftObjectPath DefaultPath = GetDefault<UNiagaraEditorSettings>()->DefaultEmptyEmitter;
	if (DefaultPath.IsValid())
	{
		if (UNiagaraEmitter* Emitter = Cast<UNiagaraEmitter>(DefaultPath.TryLoad()))
		{
			return Emitter;
		}
	}
	return LoadTemplateEmitter(TEXT("/Niagara/DefaultAssets/Templates/Emitters/Minimal.Minimal"));
}

struct FModuleLookupSpec
{
	FName EmitterName;
	FName ScriptName;
	const TCHAR* ScriptAssetPath = nullptr;
	const TCHAR* Prefix = nullptr;
};

FName EnsureModuleInStack(UNiagaraSystem* System, const FModuleLookupSpec& Spec, FNiagaraExternalEditContext& Context,
                          FNiagaraExt_ModuleTopology& OutTopology)
{
	FNiagaraExt_StackItemReference ScriptRef(System, Spec.EmitterName, Spec.ScriptName);
	FNiagaraExt_ScriptStackTopology StackTopo;
	UNiagaraExternalEditUtilities::GetScriptStackTopology(ScriptRef, StackTopo, Context);

	for (const FNiagaraExt_ModuleTopology& Mod : StackTopo.Modules)
	{
		if (Mod.ModuleName.ToString().StartsWith(Spec.Prefix, ESearchCase::IgnoreCase))
		{
			FNiagaraExt_StackItemReference ModRef(System, Spec.EmitterName, Spec.ScriptName, Mod.ModuleName);
			UNiagaraExternalEditUtilities::GetModuleTopology(ModRef, OutTopology, Context);
			return Mod.ModuleName;
		}
	}

	UNiagaraScript* ModuleAsset = LoadObject<UNiagaraScript>(nullptr, Spec.ScriptAssetPath);
	if (!ModuleAsset)
	{
		UE_LOG(LogMurimVfxBuilder, Error, TEXT("Failed to load Niagara module script '%s'."), Spec.ScriptAssetPath);
		return NAME_None;
	}
	UNiagaraExternalEditUtilities::AddModule(ScriptRef, ModuleAsset, OutTopology, Context);
	return OutTopology.ModuleName;
}

bool FindEditableInputName(const FNiagaraExt_ModuleTopology& ModTopo, std::initializer_list<const TCHAR*> Candidates,
                           FName& OutInputName)
{
	for (const TCHAR* Candidate : Candidates)
	{
		for (const FNiagaraExt_StackInputTopology& In : ModTopo.Inputs)
		{
			if (In.bIsVisible && In.bIsEditable && In.Name.ToString().Equals(Candidate, ESearchCase::IgnoreCase))
			{
				OutInputName = In.Name;
				return true;
			}
		}
	}
	return false;
}

template <typename TVal>
void SetTypedInput(const FNiagaraExt_StackItemReference& ModRef, const FNiagaraExt_ModuleTopology& ModTopo,
                   std::initializer_list<const TCHAR*> Candidates, const TVal& Value,
                   FNiagaraExternalEditContext& Context)
{
	FName InputName;
	if (!FindEditableInputName(ModTopo, Candidates, InputName))
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Editable input not found on %s::%s (first candidate '%s')."),
		       *ModRef.EmitterName.ToString(), *ModRef.ModuleName.ToString(),
		       Candidates.size() > 0 ? *Candidates.begin() : TEXT(""));
		return;
	}
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(InputName);
	FNiagaraExt_StackInputValue Val;
	if constexpr (std::is_same_v<TVal, FVector2f>)
	{
		Val.InitializeAs(FNiagaraTypeDefinition::GetVec2Struct(), reinterpret_cast<const uint8*>(&Value));
	}
	else if constexpr (std::is_same_v<TVal, FVector3f>)
	{
		Val.InitializeAs(FNiagaraTypeDefinition::GetVec3Struct(), reinterpret_cast<const uint8*>(&Value));
	}
	else
	{
		Val.InitializeAs<TVal>(Value);
	}
	UNiagaraExternalEditUtilities::SetStackInputData(InputRef, Val, Context);
}

int32 FindMatchingEnumIndex(const UEnum* Enum, const FString& DesiredValue)
{
	if (!Enum)
	{
		return INDEX_NONE;
	}
	const int32 Count = Enum->NumEnums() - 1;
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FString DisplayStr = Enum->GetDisplayNameTextByIndex(Idx).ToString();
		const FString InternalStr = Enum->GetNameStringByIndex(Idx);
		if (DisplayStr.Equals(DesiredValue, ESearchCase::IgnoreCase) ||
		    InternalStr.Equals(DesiredValue, ESearchCase::IgnoreCase))
		{
			return Idx;
		}
	}
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FString DisplayStr = Enum->GetDisplayNameTextByIndex(Idx).ToString();
		const FString InternalStr = Enum->GetNameStringByIndex(Idx);
		if (DisplayStr.Contains(DesiredValue, ESearchCase::IgnoreCase) ||
		    InternalStr.Contains(DesiredValue, ESearchCase::IgnoreCase))
		{
			return Idx;
		}
	}
	return INDEX_NONE;
}

void SetInputEnumByName(const FNiagaraExt_StackItemReference& ModRef, FName InputName, const FString& DesiredValue,
                        FNiagaraExternalEditContext& Context)
{
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(InputName);
	FNiagaraExt_StackInputValue CurVal;
	UNiagaraExternalEditUtilities::GetStackInputData(InputRef, CurVal, Context);
	const FNiagaraExt_StackInputData_Enum* EnumData = CurVal.GetPtr<FNiagaraExt_StackInputData_Enum>();
	if (!EnumData || !EnumData->Enum)
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Enum input '%s' missing on %s::%s."), *InputName.ToString(),
		       *ModRef.EmitterName.ToString(), *ModRef.ModuleName.ToString());
		return;
	}
	const int32 MatchIdx = FindMatchingEnumIndex(EnumData->Enum, DesiredValue);
	if (MatchIdx == INDEX_NONE)
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Enum value '%s' not found on '%s' (%s::%s)."), *DesiredValue,
		       *InputName.ToString(), *ModRef.EmitterName.ToString(), *ModRef.ModuleName.ToString());
		return;
	}
	FNiagaraExt_StackInputValue NewVal;
	FNiagaraExt_StackInputData_Enum& NewEnum = NewVal.InitializeAs<FNiagaraExt_StackInputData_Enum>();
	NewEnum.Enum = EnumData->Enum;
	NewEnum.EnumName = EnumData->Enum->GetNameByValue(EnumData->Enum->GetValueByIndex(MatchIdx));
	NewEnum.DisplayName = EnumData->Enum->GetDisplayNameTextByIndex(MatchIdx);
	UNiagaraExternalEditUtilities::SetStackInputData(InputRef, NewVal, Context);
}

void RebuildEditContextAfterSwitch(UNiagaraSystem* System, TUniquePtr<FNiagaraExternalEditContext>& ContextPtr,
                                   FNiagaraExt_StackItemReference& ModRef, FNiagaraExt_ModuleTopology& OutTopo)
{
	ContextPtr.Reset();
	ContextPtr = MakeUnique<FNiagaraExternalEditContext>(System);
	ModRef = FNiagaraExt_StackItemReference(System, ModRef.EmitterName, ModRef.ScriptName, ModRef.ModuleName);
	UNiagaraExternalEditUtilities::GetModuleTopology(ModRef, OutTopo, *ContextPtr);
}

void SetDynamicInputAndGetChain(const FNiagaraExt_StackItemReference& InputRef, UNiagaraScript* DynamicInputAsset,
                                FNiagaraExternalEditContext& Context, FNiagaraExt_DynamicInputChainRef& OutChain)
{
	FNiagaraExt_StackInputValue DynVal;
	DynVal.InitializeAs<FNiagaraExt_StackInputData_DynamicInput>().DynamicInputAsset = DynamicInputAsset;
	UNiagaraExternalEditUtilities::SetStackInputData(InputRef, DynVal, Context);
	UNiagaraExternalEditUtilities::GetDynamicInputChain(InputRef, OutChain, Context);
}

void SetHlslExpressionInput(const FNiagaraExt_StackItemReference& ModRef, const FNiagaraExt_ModuleTopology& ModTopo,
                            std::initializer_list<const TCHAR*> Candidates, const TCHAR* HlslExpression,
                            FNiagaraExternalEditContext& Context)
{
	FName InputName;
	if (!FindEditableInputName(ModTopo, Candidates, InputName))
	{
		return;
	}
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(InputName);
	FNiagaraExt_StackInputValue ExprVal;
	ExprVal.InitializeAs<FNiagaraExt_StackInputData_HlslExpression>().HlslExpression = HlslExpression;
	UNiagaraExternalEditUtilities::SetStackInputData(InputRef, ExprVal, Context);
}

void BindFloatMultiplyUserParam(const FNiagaraExt_StackItemReference& ModRef, FName InputName, float BaseScalar,
                                FName UserParamName, FNiagaraExternalEditContext& Context)
{
	UNiagaraScript* MulFloat =
	    LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_Float.Multiply_Float"));
	if (!MulFloat)
	{
		return;
	}
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(InputName);

	FNiagaraExt_DynamicInputChainRef Chain;
	SetDynamicInputAndGetChain(InputRef, MulFloat, Context, Chain);
	const TArray<FNiagaraExt_DynamicInputChainRef>& SubInputs = Chain.Get().Inputs;
	if (SubInputs.Num() >= 2)
	{
		FNiagaraExt_StackItemReference RefA = InputRef;
		RefA.InputNameStack.Add(SubInputs[0].Get().Name);
		FNiagaraExt_StackInputValue ValA;
		ValA.InitializeAs<FNiagaraFloat>(FNiagaraFloat(BaseScalar));
		UNiagaraExternalEditUtilities::SetStackInputData(RefA, ValA, Context);

		FNiagaraExt_StackItemReference RefB = InputRef;
		RefB.InputNameStack.Add(SubInputs[1].Get().Name);
		FNiagaraExt_StackInputValue ValB;
		FNiagaraExt_StackInputData_Linked& Linked = ValB.InitializeAs<FNiagaraExt_StackInputData_Linked>();
		Linked.LinkedVariable.Name = UserParamName;
		Linked.LinkedVariable.Type = FNiagaraTypeDefinition::GetFloatDef();
		UNiagaraExternalEditUtilities::SetStackInputData(RefB, ValB, Context);
	}
}

void BindVec3MultiplyUserParam(const FNiagaraExt_StackItemReference& ModRef, FName InputName, float WindScale,
                               FName UserParamName, FNiagaraExternalEditContext& Context)
{
	UNiagaraScript* MulVec = LoadObject<UNiagaraScript>(
	    nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_VectorByFloat.Multiply_VectorByFloat"));
	if (!MulVec)
	{
		return;
	}
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(InputName);

	FNiagaraExt_DynamicInputChainRef Chain;
	SetDynamicInputAndGetChain(InputRef, MulVec, Context, Chain);
	for (const FNiagaraExt_DynamicInputChainRef& ChildEntry : Chain.Get().Inputs)
	{
		const FNiagaraExt_DynamicInputChain& Child = ChildEntry.Get();
		FNiagaraExt_StackItemReference ChildRef = InputRef;
		ChildRef.InputNameStack.Add(Child.Name);
		if (Child.Type == FNiagaraTypeDefinition::GetVec3Def())
		{
			FNiagaraExt_StackInputValue LinkVal;
			FNiagaraExt_StackInputData_Linked& Linked = LinkVal.InitializeAs<FNiagaraExt_StackInputData_Linked>();
			Linked.LinkedVariable.Name = UserParamName;
			Linked.LinkedVariable.Type = FNiagaraTypeDefinition::GetVec3Def();
			UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, LinkVal, Context);
		}
		else if (Child.Type == FNiagaraTypeDefinition::GetFloatDef())
		{
			FNiagaraExt_StackInputValue ScalarVal;
			ScalarVal.InitializeAs<FNiagaraFloat>(FNiagaraFloat(WindScale));
			UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, ScalarVal, Context);
		}
	}
}

void ConfigureRibbonRenderer(UNiagaraEmitter* OwnerEmitter, FVersionedNiagaraEmitterData* Data,
                             const FEmitterRecipe& Recipe, UMaterialInterface* Material)
{
	UNiagaraRibbonRendererProperties* Ribbon = nullptr;
	TArray<UNiagaraRendererProperties*> SpritesToRemove;
	for (UNiagaraRendererProperties* Renderer : Data->GetRenderers())
	{
		if (UNiagaraRibbonRendererProperties* ExistingRibbon = Cast<UNiagaraRibbonRendererProperties>(Renderer))
		{
			Ribbon = ExistingRibbon;
		}
		else if (Renderer)
		{
			SpritesToRemove.Add(Renderer);
		}
	}
	if (OwnerEmitter)
	{
		for (UNiagaraRendererProperties* OldRenderer : SpritesToRemove)
		{
			OwnerEmitter->RemoveRenderer(OldRenderer, Data->Version.VersionGuid);
		}
		if (!Ribbon)
		{
			Ribbon = NewObject<UNiagaraRibbonRendererProperties>(OwnerEmitter);
			OwnerEmitter->AddRenderer(Ribbon, Data->Version.VersionGuid);
		}
	}
	if (Ribbon)
	{
		if (Material)
		{
			Ribbon->Material = Material;
		}
		Ribbon->FacingMode = ENiagaraRibbonFacingMode::Screen;
		Ribbon->Shape = ENiagaraRibbonShapeMode::Plane;
		Ribbon->TessellationMode = ENiagaraRibbonTessellationMode::Automatic;
		Ribbon->UV0Settings.DistributionMode = ENiagaraRibbonUVDistributionMode::ScaledUsingRibbonSegmentLength;
		Ribbon->bCastShadows = false;
		Ribbon->bLinkOrderUseUniqueID = false;
		Ribbon->SetIsEnabled(true);
	}
}

void ConfigureSpriteRenderer(FVersionedNiagaraEmitterData* Data, const FEmitterRecipe& Recipe,
                             UMaterialInterface* Material)
{
	for (UNiagaraRendererProperties* Renderer : Data->GetRenderers())
	{
		if (UNiagaraSpriteRendererProperties* Sprite = Cast<UNiagaraSpriteRendererProperties>(Renderer))
		{
			if (Material)
			{
				Sprite->Material = Material;
			}
			Sprite->Alignment = Recipe.Alignment;
			Sprite->FacingMode = Recipe.FacingMode;
			Sprite->SubImageSize = Recipe.SubImageSize;
			Sprite->bSubImageBlend = false;
			Sprite->bCastShadows = false;
		}
	}
}

FVector ResolveFixedBoundsHalfExtent(const FEmitterRecipe& Recipe)
{
	struct FLocalBoundEntry
	{
		const TCHAR* Name;
		double HalfX;
		double HalfY;
		double HalfZ;
	};
	// Conservative persistent half-extents per SJ_* kind: strictly enclose every placed batch + particle travel pad
	// (UNiagaraComponent::SystemFixedBounds is non-UPROPERTY, so runtime BindWorldActor tightens per actor after load).
	static constexpr FLocalBoundEntry LocalBounds[] = {
	    {TEXT("SJ_Incense"), 4500.0, 1800.0, 1200.0},
	    {TEXT("SJ_Dust"), 6400.0, 3800.0, 900.0},
	    {TEXT("SJ_Cooking"), 7400.0, 4800.0, 1100.0},
	    {TEXT("SJ_Drip"), 7200.0, 6600.0, 1500.0},
	    {TEXT("SJ_Splash"), 8600.0, 8600.0, 2100.0},
	    {TEXT("SJ_Chimney"), 9000.0, 8900.0, 2600.0},
	    {TEXT("SJ_Drain"), 9200.0, 7700.0, 1200.0},
	    {TEXT("SJ_Floaters"), 9000.0, 9000.0, 800.0},
	};
	const FString NameStr = Recipe.EmitterName.ToString();
	for (const FLocalBoundEntry& Entry : LocalBounds)
	{
		if (NameStr.Equals(Entry.Name, ESearchCase::IgnoreCase))
		{
			return FVector(Entry.HalfX, Entry.HalfY, Entry.HalfZ);
		}
	}
	if (NameStr.StartsWith(TEXT("SJ_")))
	{
		return FVector(9000.0, 9000.0, 1800.0);
	}
	return FVector(FMath::Max(6000.0, static_cast<double>(Recipe.BoxSize.X) * 0.65 + 2000.0),
	               FMath::Max(6000.0, static_cast<double>(Recipe.BoxSize.Y) * 0.65 + 2000.0),
	               FMath::Max(4000.0, static_cast<double>(Recipe.BoxSize.Z) * 0.65 + 2000.0));
}

void ConfigureEmitterPropertiesAndRenderer(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                                           UMaterialInterface* Material, bool bSuppressRenderers = false)
{
	for (FNiagaraEmitterHandle& Handle : System->GetEmitterHandles())
	{
		if (Handle.GetName() != Recipe.EmitterName)
		{
			continue;
		}
		FVersionedNiagaraEmitterData* Data = Handle.GetEmitterData();
		if (!Data)
		{
			return;
		}
		Data->SimTarget = Recipe.bUseGpuSim ? ENiagaraSimTarget::GPUComputeSim : ENiagaraSimTarget::CPUSim;
		Data->bLocalSpace = false;
		Data->bDeterminism = true;
		Data->RandomSeed = 20260101;
		Data->CalculateBoundsMode = ENiagaraEmitterCalculateBoundMode::Fixed;
		const FVector HalfExtent = ResolveFixedBoundsHalfExtent(Recipe);
		Data->FixedBounds = FBox(-HalfExtent, HalfExtent);
		// GPUComputeSim uses ManualEstimate so GetNumParticles() fence latency or dt spikes never trip
		// FixedCount's MaxInstanceCount clamp ("has exceeded the maximum particle count"), while still
		// pre-allocating PreAllocationCount slots upfront.
		Data->AllocationMode = (Data->SimTarget == ENiagaraSimTarget::GPUComputeSim)
		                           ? EParticleAllocationMode::ManualEstimate
		                           : EParticleAllocationMode::FixedCount;
		Data->PreAllocationCount = FMath::Max(1, Recipe.MaxParticles);
		Data->MaxGPUParticlesSpawnPerFrame = 0;

		if (bSuppressRenderers)
		{
			Data->bRequiresPersistentIDs = true;
			for (UNiagaraRendererProperties* Renderer : Data->GetRenderers())
			{
				if (Renderer)
				{
					Renderer->SetIsEnabled(false);
				}
			}
			return;
		}
		if (Recipe.bUseRibbonRenderer)
		{
			ConfigureRibbonRenderer(Handle.GetInstance().Emitter, Data, Recipe, Material);
			return;
		}
		ConfigureSpriteRenderer(Data, Recipe, Material);
		return;
	}
}

void ConfigureInitializeParticle(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                                 TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	FNiagaraExt_ModuleTopology InitTopo;
	const FName InitMod =
	    EnsureModuleInStack(System,
		                    {Recipe.EmitterName, TEXT("ParticleSpawnScript"),
		                     TEXT("/Niagara/Modules/Spawn/Initialization/InitializeParticle.InitializeParticle"),
		                     TEXT("InitializeParticle")},
		                    *ContextPtr, InitTopo);
	if (InitMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference InitRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), InitMod);
	const bool bRandomLifetime = Recipe.LifetimeMax > Recipe.LifetimeMin;
	SetInputEnumByName(InitRef, TEXT("Lifetime Mode"), bRandomLifetime ? TEXT("Random") : TEXT("Direct Set"),
	                   *ContextPtr);
	SetInputEnumByName(InitRef, TEXT("Color Mode"), TEXT("Direct Set"), *ContextPtr);
	if (Recipe.bUseRibbonRenderer)
	{
		SetInputEnumByName(InitRef, TEXT("Ribbon Width Mode"), TEXT("Direct Set"), *ContextPtr);
	}
	else
	{
		SetInputEnumByName(InitRef, TEXT("Sprite Size Mode"), TEXT("Non-Uniform"), *ContextPtr);
	}
	RebuildEditContextAfterSwitch(System, ContextPtr, InitRef, InitTopo);

	if (bRandomLifetime)
	{
		SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime Min")}, FNiagaraFloat(Recipe.LifetimeMin),
		                             *ContextPtr);
		SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime Max")}, FNiagaraFloat(Recipe.LifetimeMax),
		                             *ContextPtr);
	}
	else
	{
		SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime")}, FNiagaraFloat(Recipe.LifetimeMin),
		                             *ContextPtr);
	}
	SetTypedInput<FLinearColor>(InitRef, InitTopo, {TEXT("Color")}, Recipe.BaseColor, *ContextPtr);
	if (Recipe.bUseRibbonRenderer)
	{
		SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Ribbon Width")}, FNiagaraFloat(Recipe.RibbonWidth),
		                             *ContextPtr);
	}
	else
	{
		SetTypedInput<FVector2f>(InitRef, InitTopo, {TEXT("Sprite Size")}, Recipe.SpriteSize, *ContextPtr);
	}
}

void BindUniformSubUvRange(const FNiagaraExt_StackItemReference& FloatInRef, UNiagaraScript* UniformRange,
                           float MaxExclusiveBound, FNiagaraExternalEditContext& Context)
{
	FNiagaraExt_DynamicInputChainRef RangeChain;
	SetDynamicInputAndGetChain(FloatInRef, UniformRange, Context, RangeChain);
	for (const FNiagaraExt_DynamicInputChainRef& ChildEntry : RangeChain.Get().Inputs)
	{
		const FName ChildName = ChildEntry.Get().Name;
		FNiagaraExt_StackItemReference ChildRef = FloatInRef;
		ChildRef.InputNameStack.Add(ChildName);
		if (ChildName.ToString().Contains(TEXT("Min"), ESearchCase::IgnoreCase))
		{
			FNiagaraExt_StackInputValue MinV;
			MinV.InitializeAs<FNiagaraFloat>(FNiagaraFloat(0.0f));
			UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, MinV, Context);
		}
		else if (ChildName.ToString().Contains(TEXT("Max"), ESearchCase::IgnoreCase))
		{
			FNiagaraExt_StackInputValue MaxV;
			MaxV.InitializeAs<FNiagaraFloat>(FNiagaraFloat(MaxExclusiveBound));
			UNiagaraExternalEditUtilities::SetStackInputData(ChildRef, MaxV, Context);
		}
	}
}

void ConfigureSubUvRandomization(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                                 TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	if (!Recipe.bRandomizeSubUV)
	{
		return;
	}
	FNiagaraExt_SetParameterEntry SubImgEntry;
	SubImgEntry.Variable.Name = TEXT("Particles.SubImageIndex");
	SubImgEntry.Variable.Type = FNiagaraTypeDefinition::GetFloatDef();
	SubImgEntry.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(0.0f));

	FNiagaraExt_StackItemReference SpawnRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"));
	FNiagaraExt_ModuleTopology SetParamTopo;
	UNiagaraExternalEditUtilities::AddSetParametersModule(SpawnRef, {SubImgEntry}, SetParamTopo, *ContextPtr);
	if (SetParamTopo.ModuleName.IsNone())
	{
		return;
	}

	UNiagaraScript* FloorFloat =
	    LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Math/Floor_Float.Floor_Float"));
	UNiagaraScript* UniformRange = LoadObject<UNiagaraScript>(
	    nullptr, TEXT("/Niagara/DynamicInputs/UniformRange/UniformRangedFloat.UniformRangedFloat"));
	if (!FloorFloat || !UniformRange)
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Missing Floor_Float or UniformRangedFloat dynamic input."));
		return;
	}

	FNiagaraExt_StackItemReference InputRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"),
	                                        SetParamTopo.ModuleName);
	InputRef.InputNameStack.Add(TEXT("Particles.SubImageIndex"));

	FNiagaraExt_DynamicInputChainRef FloorChain;
	SetDynamicInputAndGetChain(InputRef, FloorFloat, *ContextPtr, FloorChain);
	if (FloorChain.Get().Inputs.Num() >= 1)
	{
		FNiagaraExt_StackItemReference FloatInRef = InputRef;
		FloatInRef.InputNameStack.Add(FloorChain.Get().Inputs[0].Get().Name);
		const float FrameCount = static_cast<float>(FMath::Max(1.0, Recipe.SubImageSize.X * Recipe.SubImageSize.Y));
		BindUniformSubUvRange(FloatInRef, UniformRange, FrameCount - 0.0001f, *ContextPtr);
	}
}

void ConfigureLandscapeSnap(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                            TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	if (!Recipe.bSnapToLandscape)
	{
		return;
	}
	FNiagaraExt_ModuleTopology LandTopo;
	const FName LandMod = EnsureModuleInStack(System,
	                                          {Recipe.EmitterName, TEXT("ParticleSpawnScript"),
	                                           TEXT("/Niagara/Modules/Landscape/SampleLandscape.SampleLandscape"),
	                                           TEXT("SampleLandscape")},
	                                          *ContextPtr, LandTopo);
	if (LandMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference LandRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), LandMod);
	SetTypedInput<FNiagaraBool>(LandRef, LandTopo, {TEXT("Apply Height To Position")}, FNiagaraBool(true), *ContextPtr);
	RebuildEditContextAfterSwitch(System, ContextPtr, LandRef, LandTopo);
	SetTypedInput<FNiagaraFloat>(LandRef, LandTopo, {TEXT("Height Offset")},
	                             FNiagaraFloat(Recipe.LandscapeHeightOffset), *ContextPtr);
}

void ConfigureEmitterSpawnRate(UNiagaraSystem* System, FName EmitterName, float SpawnRate,
                               FNiagaraExternalEditContext& Context)
{
	FNiagaraExt_ModuleTopology SpawnRateTopo;
	const FName SpawnRateMod =
	    EnsureModuleInStack(System,
		                    {EmitterName, TEXT("EmitterUpdateScript"),
		                     TEXT("/Niagara/Modules/Emitter/SpawnRate.SpawnRate"), TEXT("SpawnRate")},
		                    Context, SpawnRateTopo);
	if (!SpawnRateMod.IsNone())
	{
		FNiagaraExt_StackItemReference ModRef(System, EmitterName, TEXT("EmitterUpdateScript"), SpawnRateMod);
		FName SpawnInput;
		if (FindEditableInputName(SpawnRateTopo, {TEXT("SpawnRate")}, SpawnInput))
		{
			BindFloatMultiplyUserParam(ModRef, SpawnInput, SpawnRate, MurimNiagaraParams::SpawnRateScale, Context);
		}
	}
}

void ConfigureSpawnModules(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                           TUniquePtr<FNiagaraExternalEditContext>& ContextPtr, bool bHasSpawnRate = true)
{
	if (bHasSpawnRate)
	{
		ConfigureEmitterSpawnRate(System, Recipe.EmitterName, Recipe.SpawnRate, *ContextPtr);
	}

	ConfigureInitializeParticle(System, Recipe, ContextPtr);
	ConfigureSubUvRandomization(System, Recipe, ContextPtr);

	FNiagaraExt_ModuleTopology BoxTopo;
	const FName BoxMod =
	    EnsureModuleInStack(System,
		                    {Recipe.EmitterName, TEXT("ParticleSpawnScript"),
		                     TEXT("/Niagara/Modules/Spawn/Location/BoxLocation.BoxLocation"), TEXT("BoxLocation")},
		                    *ContextPtr, BoxTopo);
	if (!BoxMod.IsNone())
	{
		FNiagaraExt_StackItemReference BoxRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), BoxMod);
		SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Size")}, Recipe.BoxSize, *ContextPtr);
		SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Offset"), TEXT("Offset")}, Recipe.BoxOffset, *ContextPtr);
	}
	ConfigureLandscapeSnap(System, Recipe, ContextPtr);

	FNiagaraExt_ModuleTopology VelTopo;
	const FName VelMod =
	    EnsureModuleInStack(System,
		                    {Recipe.EmitterName, TEXT("ParticleSpawnScript"),
		                     TEXT("/Niagara/Modules/Spawn/Velocity/AddVelocity.AddVelocity"), TEXT("AddVelocity")},
		                    *ContextPtr, VelTopo);
	if (!VelMod.IsNone())
	{
		FNiagaraExt_StackItemReference VelRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), VelMod);
		SetTypedInput<FVector3f>(VelRef, VelTopo, {TEXT("Velocity")}, Recipe.BaseVelocity, *ContextPtr);
	}
}

void ConfigureWindDrag(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
{
	if (Recipe.WindDrag <= 0.0f)
	{
		return;
	}
	FNiagaraExt_ModuleTopology DragTopo;
	const FName DragMod = EnsureModuleInStack(System,
	                                          {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
	                                           TEXT("/Niagara/Modules/Update/Forces/Drag.Drag"), TEXT("Drag")},
	                                          Context, DragTopo);
	if (!DragMod.IsNone())
	{
		FNiagaraExt_StackItemReference DragRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), DragMod);
		SetTypedInput<FNiagaraFloat>(DragRef, DragTopo, {TEXT("Drag"), TEXT("Linear Drag")},
		                             FNiagaraFloat(Recipe.WindDrag), Context);
	}
	if (!FMath::IsNearlyZero(Recipe.BaseVelocity.Z))
	{
		FNiagaraExt_ModuleTopology AccelTopo;
		const FName AccelMod = EnsureModuleInStack(
		    System,
		    {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
			 TEXT("/Niagara/Modules/Update/Forces/AccelerationForce.AccelerationForce"), TEXT("AccelerationForce")},
		    Context, AccelTopo);
		if (!AccelMod.IsNone())
		{
			FNiagaraExt_StackItemReference AccelRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), AccelMod);
			// Counteract vertical drag so terminal fall speed stays locked to BaseVelocity.Z.
			const FVector3f TerminalHoldAccel(0.0f, 0.0f, Recipe.WindDrag * Recipe.BaseVelocity.Z);
			SetTypedInput<FVector3f>(AccelRef, AccelTopo, {TEXT("Acceleration")}, TerminalHoldAccel, Context);
		}
	}
}

void ConfigureUpdateForces(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
{
	if (Recipe.WindScale > 0.0f)
	{
		FNiagaraExt_ModuleTopology WindTopo;
		const FName WindMod =
		    EnsureModuleInStack(System,
			                    {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
			                     TEXT("/Niagara/Modules/Update/Forces/WindForce.WindForce"), TEXT("WindForce")},
			                    Context, WindTopo);
		FName WindInput;
		if (!WindMod.IsNone() &&
		    FindEditableInputName(WindTopo, {TEXT("Wind Velocity"), TEXT("Wind Speed"), TEXT("Wind")}, WindInput))
		{
			FNiagaraExt_StackItemReference WindRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), WindMod);
			BindVec3MultiplyUserParam(WindRef, WindInput, Recipe.WindScale, MurimNiagaraParams::WindVector, Context);
		}
		ConfigureWindDrag(System, Recipe, Context);
	}

	if (Recipe.CurlStrength > 0.0f)
	{
		FNiagaraExt_ModuleTopology CurlTopo;
		const FName CurlMod = EnsureModuleInStack(System,
		                                          {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
		                                           TEXT("/Niagara/Modules/Update/Forces/CurlNoiseForce.CurlNoiseForce"),
		                                           TEXT("CurlNoiseForce")},
		                                          Context, CurlTopo);
		if (!CurlMod.IsNone())
		{
			FNiagaraExt_StackItemReference CurlRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), CurlMod);
			SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Strength")},
			                             FNiagaraFloat(Recipe.CurlStrength), Context);
			SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Frequency")},
			                             FNiagaraFloat(Recipe.CurlFrequency), Context);
		}
	}

	// Integrate AddVelocity, WindForce, and CurlNoiseForce into particle Position every update.
	FNiagaraExt_ModuleTopology SolveTopo;
	EnsureModuleInStack(System,
	                    {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
	                     TEXT("/Niagara/Modules/Solvers/SolveForcesAndVelocity.SolveForcesAndVelocity"),
	                     TEXT("SolveForcesAndVelocity")},
	                    Context, SolveTopo);
}

void ConfigureSpriteFacingModule(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                                 TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	if (!Recipe.bHorizontalFlat && !Recipe.bCurlBankedFacing)
	{
		return;
	}
	FNiagaraExt_ModuleTopology FaceTopo;
	const FName FaceMod = EnsureModuleInStack(
	    System,
	    {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
		 TEXT("/Niagara/Modules/Update/Renderers/Sprite/SpriteFacingAndAlignment.SpriteFacingAndAlignment"),
		 TEXT("SpriteFacingAndAlignment")},
	    *ContextPtr, FaceTopo);
	if (FaceMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference FaceRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), FaceMod);
	SetTypedInput<FNiagaraBool>(FaceRef, FaceTopo, {TEXT("WriteFacing")}, FNiagaraBool(true), *ContextPtr);
	SetTypedInput<FNiagaraBool>(FaceRef, FaceTopo, {TEXT("WriteAlignment")}, FNiagaraBool(true), *ContextPtr);
	RebuildEditContextAfterSwitch(System, ContextPtr, FaceRef, FaceTopo);
	if (!Recipe.bCurlBankedFacing)
	{
		SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Facing")}, FVector3f(0.0f, 0.0f, 1.0f), *ContextPtr);
		SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Alignment")}, FVector3f(1.0f, 0.0f, 0.0f),
		                         *ContextPtr);
		return;
	}
	SetHlslExpressionInput(
	    FaceRef, FaceTopo, {TEXT("Sprite Facing")},
	    TEXT("normalize(float3(Particles.Velocity.x * 0.012 + sin(Particles.Age * 3.1 + Particles.UniqueID * 1.73), "
		     "Particles.Velocity.y * 0.012 + cos(Particles.Age * 2.7 + Particles.UniqueID * 2.41), 1.25 + 0.75 * "
		     "sin(Particles.Age * 2.1 + Particles.UniqueID * 1.19)))"),
	    *ContextPtr);
	SetHlslExpressionInput(
	    FaceRef, FaceTopo, {TEXT("Sprite Alignment")},
	    TEXT("normalize(float3(Particles.Velocity.x + 1.0, Particles.Velocity.y, 0.25 * Particles.Velocity.z))"),
	    *ContextPtr);
}

void ConfigureUpdateAppearance(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                               TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	if (Recipe.bExpandSize)
	{
		FNiagaraExt_ModuleTopology ScaleTopo;
		const FName ScaleMod = EnsureModuleInStack(
		    System,
		    {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
			 TEXT("/Niagara/Modules/Update/Size/ScaleSpriteSize.ScaleSpriteSize"), TEXT("ScaleSpriteSize")},
		    *ContextPtr, ScaleTopo);
		if (!ScaleMod.IsNone())
		{
			FNiagaraExt_StackItemReference ScaleRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), ScaleMod);
			SetInputEnumByName(ScaleRef, TEXT("Scale Sprite Size Mode"), TEXT("Uniform Curve"), *ContextPtr);
			RebuildEditContextAfterSwitch(System, ContextPtr, ScaleRef, ScaleTopo);
			SetTypedInput<FNiagaraFloat>(ScaleRef, ScaleTopo, {TEXT("Uniform Curve Scale")}, FNiagaraFloat(2.4f),
			                             *ContextPtr);
		}
	}

	if (Recipe.bEnableSubUV && !Recipe.bRandomizeSubUV)
	{
		FNiagaraExt_ModuleTopology SubUvTopo;
		const FName SubUvMod = EnsureModuleInStack(System,
		                                           {Recipe.EmitterName, TEXT("ParticleUpdateScript"),
		                                            TEXT("/Niagara/Modules/Update/SubUV/SubUVAnimation.SubUVAnimation"),
		                                            TEXT("SubUVAnimation")},
		                                           *ContextPtr, SubUvTopo);
		if (!SubUvMod.IsNone())
		{
			FNiagaraExt_StackItemReference SubUvRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), SubUvMod);
			const float NumFrames = static_cast<float>(FMath::Max(1.0, Recipe.SubImageSize.X * Recipe.SubImageSize.Y));
			SetTypedInput<FNiagaraFloat>(SubUvRef, SubUvTopo, {TEXT("Number Of Frames")}, FNiagaraFloat(NumFrames),
			                             *ContextPtr);
			SetTypedInput<FNiagaraFloat>(SubUvRef, SubUvTopo,
			                             {TEXT("SubUV Lookup Index"), TEXT("Start Frame"), TEXT("Sub Image Index")},
			                             FNiagaraFloat(0.0f), *ContextPtr);
		}
	}

	ConfigureSpriteFacingModule(System, Recipe, ContextPtr);
}

void ConfigureUpdateModules(UNiagaraSystem* System, const FEmitterRecipe& Recipe,
                            TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	ConfigureUpdateForces(System, Recipe, *ContextPtr);
	ConfigureUpdateAppearance(System, Recipe, ContextPtr);
}

struct FCustomHlslPinSpec
{
	FName ParameterName;
	FName HlslPinName;
	FNiagaraTypeDefinition Type;
};

UNiagaraNodeWithDynamicPins* SpawnParameterMapNode(UNiagaraGraph* Graph, const TCHAR* ClassPath)
{
	UClass* NodeClass = StaticLoadClass(UNiagaraNodeWithDynamicPins::StaticClass(), nullptr, ClassPath);
	if (!NodeClass)
	{
		UE_LOG(LogMurimVfxBuilder, Error, TEXT("Failed to load Niagara graph node class '%s'."), ClassPath);
		return nullptr;
	}
	UNiagaraNodeWithDynamicPins* Node =
	    NewObject<UNiagaraNodeWithDynamicPins>(Graph, NodeClass, NAME_None, RF_Transactional);
	Node->CreateNewGuid();
	Node->PostPlacedNewNode();
	Node->AllocateDefaultPins();
	Graph->AddNode(Node, /*bFromUI=*/false, /*bSelectNewNode=*/false);
	return Node;
}

UEdGraphPin* FindDynamicAddPin(UNiagaraNodeWithDynamicPins* Node, EEdGraphPinDirection Direction)
{
	static const FName DynamicAddPinSubCategory(TEXT("DynamicAddPin"));
	if (!Node)
	{
		return nullptr;
	}
	for (UEdGraphPin* Pin : Node->Pins)
	{
		if (Pin && Pin->Direction == Direction && Pin->PinType.PinCategory == UEdGraphSchema_Niagara::PinCategoryMisc &&
		    Pin->PinType.PinSubCategory == DynamicAddPinSubCategory)
		{
			return Pin;
		}
	}
	return nullptr;
}

UEdGraphPin* AddDynamicTypedPin(UNiagaraGraph* Graph, UNiagaraNodeWithDynamicPins* TargetNode,
                                EEdGraphPinDirection Direction, const FNiagaraTypeDefinition& Type,
                                FName DesiredPinName)
{
	UEdGraphPin* AddPin = FindDynamicAddPin(TargetNode, Direction);
	if (!Graph || !AddPin)
	{
		return nullptr;
	}

	// Use exported/virtual PinConnectionListChanged + CommitEditablePinName to convert the dynamic
	// Add pin inside NiagaraEditor.dll without calling unexported RequestNewTypedPin/AddParameterPin.
	UEdGraphNode* TempNode = NewObject<UEdGraphNode>(Graph, NAME_None, RF_Transient);
	const EEdGraphPinDirection TempDirection = (Direction == EGPD_Input) ? EGPD_Output : EGPD_Input;
	UEdGraphPin* TempPin =
	    TempNode->CreatePin(TempDirection, UEdGraphSchema_Niagara::TypeDefinitionToPinType(Type), DesiredPinName);
	if (!TempPin)
	{
		return nullptr;
	}

	TempPin->MakeLinkTo(AddPin);
	TargetNode->PinConnectionListChanged(AddPin);
	TempPin->BreakAllPinLinks(/*bNotifyNodes=*/false);
	TempNode->RemovePin(TempPin);

	if (AddPin->PinName != DesiredPinName)
	{
		TargetNode->CommitEditablePinName(FText::FromName(DesiredPinName), AddPin, /*bSuppressEvents=*/false);
	}
	return AddPin;
}

void SetCustomHlslCode(UNiagaraNodeCustomHlsl* HlslNode, const FString& HlslCode)
{
	if (!HlslNode)
	{
		return;
	}
	if (FStrProperty* CustomHlslProp =
	        FindFProperty<FStrProperty>(UNiagaraNodeCustomHlsl::StaticClass(), TEXT("CustomHlsl")))
	{
		HlslNode->Modify();
		CustomHlslProp->SetPropertyValue_InContainer(HlslNode, HlslCode);
		FPropertyChangedEvent PropEvent(CustomHlslProp);
		HlslNode->PostEditChangeProperty(PropEvent);
		HlslNode->MarkNodeRequiresSynchronization(TEXT("SetCustomHlslCode"), true);
	}
}

/** The nodes of one scratch pad module that its typed pins connect. */
struct FHlslModuleNodes
{
	UNiagaraNodeWithDynamicPins* MapGet = nullptr;
	UNiagaraNodeWithDynamicPins* MapSet = nullptr;
	UNiagaraNodeCustomHlsl* Hlsl = nullptr;
};

UNiagaraScript* CreateEmptyModuleScript(UNiagaraSystem* System, FName ModuleName, UNiagaraGraph*& OutGraph)
{
	UNiagaraScript* Script = NewObject<UNiagaraScript>(System, ModuleName, RF_Transactional);
	Script->CheckVersionDataAvailable();
	Script->SetUsage(ENiagaraScriptUsage::Module);
	if (FVersionedNiagaraScriptData* ScriptData = Script->GetLatestScriptData())
	{
		ScriptData->ModuleUsageBitmask = static_cast<int32>(ENiagaraScriptUsageMask::Particle);
	}

	UNiagaraScriptSource* Source = NewObject<UNiagaraScriptSource>(Script, NAME_None, RF_Transactional);
	OutGraph = NewObject<UNiagaraGraph>(Source, NAME_None, RF_Transactional);
	Source->NodeGraph = OutGraph;
	Script->SetLatestSource(Source);
	return Script;
}

/** Adds the map input, get, HLSL, set and output nodes and threads the parameter map through them. */
bool AddHlslModuleNodes(UNiagaraGraph* Graph, const FString& HlslCode, FHlslModuleNodes& OutNodes)
{
	FGraphNodeCreator<UNiagaraNodeInput> InCreator(*Graph);
	UNiagaraNodeInput* MapIn = InCreator.CreateNode(false);
	MapIn->Input = FNiagaraVariable(FNiagaraTypeDefinition::GetParameterMapDef(), TEXT("InputMap"));
	MapIn->Usage = ENiagaraInputNodeUsage::Parameter;
	InCreator.Finalize();

	FGraphNodeCreator<UNiagaraNodeOutput> OutCreator(*Graph);
	UNiagaraNodeOutput* MapOut = OutCreator.CreateNode(false);
	MapOut->SetUsage(ENiagaraScriptUsage::Module);
	MapOut->Outputs.Add(FNiagaraVariable(FNiagaraTypeDefinition::GetParameterMapDef(), TEXT("OutputMap")));
	OutCreator.Finalize();

	OutNodes.MapGet = SpawnParameterMapNode(Graph, TEXT("/Script/NiagaraEditor.NiagaraNodeParameterMapGet"));
	OutNodes.MapSet = SpawnParameterMapNode(Graph, TEXT("/Script/NiagaraEditor.NiagaraNodeParameterMapSet"));
	if (!OutNodes.MapGet || !OutNodes.MapSet)
	{
		return false;
	}

	FGraphNodeCreator<UNiagaraNodeCustomHlsl> HlslCreator(*Graph);
	OutNodes.Hlsl = HlslCreator.CreateNode(false);
	OutNodes.Hlsl->ScriptUsage = ENiagaraScriptUsage::Module;
	HlslCreator.Finalize();
	SetCustomHlslCode(OutNodes.Hlsl, HlslCode);

	MapIn->GetOutputPin(0)->MakeLinkTo(OutNodes.MapGet->GetInputPin(0));
	MapIn->GetOutputPin(0)->MakeLinkTo(OutNodes.MapSet->GetInputPin(0));
	OutNodes.MapSet->GetOutputPin(0)->MakeLinkTo(MapOut->GetInputPin(0));
	return true;
}

/** DataInstance.Alive reads as true where nothing has written it yet. */
void DefaultBoolInputsToTrue(UNiagaraNodeWithDynamicPins* MapGet)
{
	FString TrueBoolDefault;
	const FNiagaraBool TrueVal(true);
	FNiagaraTypeDefinition::GetBoolStruct()->ExportText(TrueBoolDefault, &TrueVal, nullptr, nullptr, PPF_None, nullptr);
	const FEdGraphPinType BoolPinType =
	    UEdGraphSchema_Niagara::TypeDefinitionToPinType(FNiagaraTypeDefinition::GetBoolDef());
	for (UEdGraphPin* Pin : MapGet->Pins)
	{
		if (Pin && Pin->Direction == EGPD_Input && Pin->PinType == BoolPinType)
		{
			Pin->DefaultValue = TrueBoolDefault;
		}
	}
}

void LinkPins(UEdGraphPin* From, UEdGraphPin* To)
{
	if (From && To)
	{
		From->MakeLinkTo(To);
	}
}

UNiagaraScript* CreateScratchPadHlslModule(UNiagaraSystem* System, FName ModuleName, const FString& HlslCode,
                                           const TArray<FCustomHlslPinSpec>& Inputs,
                                           const TArray<FCustomHlslPinSpec>& Outputs)
{
	UNiagaraGraph* Graph = nullptr;
	UNiagaraScript* Script = CreateEmptyModuleScript(System, ModuleName, Graph);
	FHlslModuleNodes Nodes;
	if (!AddHlslModuleNodes(Graph, HlslCode, Nodes))
	{
		return nullptr;
	}

	for (const FCustomHlslPinSpec& Spec : Inputs)
	{
		UEdGraphPin* GetPin = AddDynamicTypedPin(Graph, Nodes.MapGet, EGPD_Output, Spec.Type, Spec.ParameterName);
		if (GetPin && Spec.ParameterName == FName(TEXT("DataInstance.Alive")))
		{
			DefaultBoolInputsToTrue(Nodes.MapGet);
		}
		LinkPins(GetPin, AddDynamicTypedPin(Graph, Nodes.Hlsl, EGPD_Input, Spec.Type, Spec.HlslPinName));
	}

	for (const FCustomHlslPinSpec& Spec : Outputs)
	{
		UEdGraphPin* HlslOut = AddDynamicTypedPin(Graph, Nodes.Hlsl, EGPD_Output, Spec.Type, Spec.HlslPinName);
		LinkPins(HlslOut, AddDynamicTypedPin(Graph, Nodes.MapSet, EGPD_Input, Spec.Type, Spec.ParameterName));
	}

	Graph->NotifyGraphChanged();
	System->ScratchPadScripts.Add(Script);
	return Script;
}

// All outdoor weather systems run on GPUComputeSim (DXC/FXC HLSL), which supports dynamic [loop]
// and early exit when Slot >= Count or bSheltered becomes true.
// Spawn stage does NOT read DataInstance.Alive (uninitialized in ParticleSpawnScript -> default false).
constexpr TCHAR ShelterGridKillHlslTemplate[] =
    TEXT("bool bSheltered = false;\n"
         "int NumCells, NumBoxes2, NumIndices;\n"
         "ShelterCells.Length(NumCells);\n"
         "ShelterRoofBoxes.Length(NumBoxes2);\n"
         "ShelterIndices.Length(NumIndices);\n"
         "float3 Pos1 = ParticlePos;\n"
         "float3 Pos0 = Pos1 - ParticleVel * max(DeltaTime, 0.0);\n"
         "float HalfExt = 0.5 * max(max(abs(SpriteSize.x), abs(SpriteSize.y)), 0.0);\n"
         "float MinX = min(Pos0.x, Pos1.x) - HalfExt, MaxX = max(Pos0.x, Pos1.x) + HalfExt;\n"
         "float MinY = min(Pos0.y, Pos1.y) - HalfExt, MaxY = max(Pos0.y, Pos1.y) + HalfExt;\n"
         "float MinZ = min(Pos0.z, Pos1.z) - HalfExt, MaxZ = max(Pos0.z, Pos1.z) + HalfExt;\n"
         "bool bActive = (__ALIVE__) && (NumCells >= 4609) && (NumBoxes2 >= 2) && (NumIndices > 0)\n"
         "    && (MinZ <= 5200.0) && (MaxX >= -26400.0) && (MinX <= 24800.0)\n"
         "    && (MaxY >= -28800.0) && (MinY <= 28800.0);\n"
         "[branch]\n"
         "if (bActive)\n"
         "{\n"
         "    int C0 = min(max((int)floor((MinX + 26400.0) / 800.0), 0), 63);\n"
         "    int C1 = min(max((int)floor((MaxX + 26400.0) / 800.0), 0), 63);\n"
         "    int R0 = min(max((int)floor((MinY + 28800.0) / 800.0), 0), 71);\n"
         "    int R1 = min(max((int)floor((MaxY + 28800.0) / 800.0), 0), 71);\n"
         "    int NumR = (R1 != R0) ? 2 : 1;\n"
         "    int NumC = (C1 != C0) ? 2 : 1;\n"
         "    [loop]\n"
         "    for (int ri = 0; ri < NumR && !bSheltered; ++ri)\n"
         "    {\n"
         "        int R = (ri == 0) ? R0 : R1;\n"
         "        [loop]\n"
         "        for (int ci = 0; ci < NumC && !bSheltered; ++ci)\n"
         "        {\n"
         "            int C = (ci == 0) ? C0 : C1;\n"
         "            int StartIdx, EndIdx;\n"
         "            ShelterCells.Get(R * 64 + C, StartIdx);\n"
         "            ShelterCells.Get(R * 64 + C + 1, EndIdx);\n"
         "            int Count = min(max(EndIdx - StartIdx, 0), 32);\n"
         "            [loop]\n"
         "            for (int Slot = 0; Slot < Count; ++Slot)\n"
         "            {\n"
         "                int FlatIdx = StartIdx + Slot;\n"
         "                if (FlatIdx < 0 || FlatIdx >= NumIndices) { continue; }\n"
         "                int BoxIdx;\n"
         "                ShelterIndices.Get(FlatIdx, BoxIdx);\n"
         "                int PairBase = BoxIdx * 2;\n"
         "                if (PairBase >= 0 && PairBase + 1 < NumBoxes2)\n"
         "                {\n"
         "                    float4 XYBounds;\n"
         "                    ShelterRoofBoxes.Get(PairBase, XYBounds);\n"
         "                    if ((MaxX >= XYBounds.x) && (MinX <= XYBounds.z) &&\n"
         "                        (MaxY >= XYBounds.y) && (MinY <= XYBounds.w))\n"
         "                    {\n"
         "                        float4 ZBounds;\n"
         "                        ShelterRoofBoxes.Get(PairBase + 1, ZBounds);\n"
         "                        if ((MaxZ >= ZBounds.x) && (MinZ <= ZBounds.y))\n"
         "                        {\n"
         "                            bSheltered = true;\n"
         "                            break;\n"
         "                        }\n"
         "                    }\n"
         "                }\n"
         "            }\n"
         "        }\n"
         "    }\n"
         "}\n"
         "OutAlive = (__ALIVE__) && !bSheltered;\n");

FString BuildShelterGridKillHlsl(bool bIsSpawnStage)
{
	const TCHAR* AliveGate = bIsSpawnStage ? TEXT("true") : TEXT("InAlive");
	return FString(ShelterGridKillHlslTemplate).Replace(TEXT("__ALIVE__"), AliveGate);
}

UNiagaraScript* CreateShelterGridKillModule(UNiagaraSystem* System, bool bIsSpawnStage)
{
	const FString ShelterHlsl = BuildShelterGridKillHlsl(bIsSpawnStage);
	TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("Particles.Position"), TEXT("ParticlePos"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.Velocity"), TEXT("ParticleVel"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.SpriteSize"), TEXT("SpriteSize"), FNiagaraTypeDefinition::GetVec2Def()},
	    {TEXT("Engine.DeltaTime"), TEXT("DeltaTime"), FNiagaraTypeDefinition::GetFloatDef()},
	    {MurimNiagaraParams::ShelterCells, TEXT("ShelterCells"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayInt32::StaticClass())},
	    {MurimNiagaraParams::ShelterIndices, TEXT("ShelterIndices"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayInt32::StaticClass())},
	    {MurimNiagaraParams::ShelterRoofBoxes, TEXT("ShelterRoofBoxes"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat4::StaticClass())},
	};
	if (!bIsSpawnStage)
	{
		Inputs.Add({TEXT("DataInstance.Alive"), TEXT("InAlive"), FNiagaraTypeDefinition::GetBoolDef()});
	}
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("DataInstance.Alive"), TEXT("OutAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	};
	const FName ModName =
	    bIsSpawnStage ? FName(TEXT("MurimShelterGridKillSpawn")) : FName(TEXT("MurimShelterGridKillUpdate"));
	return CreateScratchPadHlslModule(System, ModName, ShelterHlsl, Inputs, Outputs);
}

UNiagaraScript* CreateSourceContainmentSpawnModule(UNiagaraSystem* System, const FVector3f& BoxHalf)
{
	const float SafeHalfX = FMath::Max(BoxHalf.X, 1.0f);
	const float SafeHalfY = FMath::Max(BoxHalf.Y, 1.0f);
	const float SafeHalfZ = FMath::Max(BoxHalf.Z, 1.0f);
	const FString SpawnHlsl = FString::Printf(
	    TEXT("int NumLocs;\n"
		     "SourceLocations.Length(NumLocs);\n"
		     "int NumExts;\n"
		     "SourceExtents.Length(NumExts);\n"
		     "int NumSources = min(NumLocs, NumExts);\n"
		     "bool bMulti = (NumSources > 0);\n"
		     "float3 Rel = ParticlePos - OwnerPos;\n"
		     "float3 SafeHalf = float3(%.4f, %.4f, %.4f);\n"
		     "float3 NormOff = clamp(Rel / SafeHalf, float3(-1.0, -1.0, -1.0), float3(1.0, 1.0, 1.0));\n"
		     "float Hash01 = frac(abs(sin(dot(Rel, float3(12.9898, 78.233, 37.719))) * 43758.5453));\n"
		     "int SafeSources = max(NumSources, 1);\n"
		     "int RawIdx = (int)floor(Hash01 * (float)SafeSources);\n"
		     "int SafeIdx = bMulti ? min(max(RawIdx, 0), NumSources - 1) : 0;\n"
		     "float3 PickedLoc;\n"
		     "float3 PickedExt;\n"
		     "SourceLocations.Get(SafeIdx, PickedLoc);\n"
		     "SourceExtents.Get(SafeIdx, PickedExt);\n"
		     "bool bMultiValid = (PickedExt.x > 1.0) && (PickedExt.y > 1.0) && (PickedExt.z > 1.0);\n"
		     "float3 MultiPos = PickedLoc + NormOff * PickedExt;\n"
		     "OutPosition = bMulti ? MultiPos : ParticlePos;\n"
		     "OutSiteLoc = bMulti ? PickedLoc : SourceCenter;\n"
		     "OutSiteExt = bMulti ? PickedExt : SourceExtent;\n"
		     "bool bHasSingle = (SourceExtent.x > 1.0) && (SourceExtent.y > 1.0) && (SourceExtent.z > 1.0);\n"
		     "float3 SingleDelta = abs(ParticlePos - SourceCenter);\n"
		     "bool bOutsideSingle = (SingleDelta.x > SourceExtent.x) || (SingleDelta.y > SourceExtent.y) || "
		     "(SingleDelta.z > SourceExtent.z);\n"
		     "bool bSingleOk = !(bHasSingle && bOutsideSingle);\n"
		     "OutAlive = bMulti ? bMultiValid : bSingleOk;\n"
		     "OutVelocity = (SimulationSpeed <= 0.0001) ? float3(0.0, 0.0, 0.0) : ParticleVel;\n"),
	    SafeHalfX, SafeHalfY, SafeHalfZ);

	const TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("Particles.Position"), TEXT("ParticlePos"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.Velocity"), TEXT("ParticleVel"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Engine.Owner.Position"), TEXT("OwnerPos"), FNiagaraTypeDefinition::GetPositionDef()},
	    {MurimNiagaraParams::SourceCenter, TEXT("SourceCenter"), FNiagaraTypeDefinition::GetVec3Def()},
	    {MurimNiagaraParams::SourceExtent, TEXT("SourceExtent"), FNiagaraTypeDefinition::GetVec3Def()},
	    {MurimNiagaraParams::SourceLocations, TEXT("SourceLocations"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass())},
	    {MurimNiagaraParams::SourceExtents, TEXT("SourceExtents"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat3::StaticClass())},
	    {MurimNiagaraParams::SimulationSpeed, TEXT("SimulationSpeed"), FNiagaraTypeDefinition::GetFloatDef()},
	};
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("DataInstance.Alive"), TEXT("OutAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	    {TEXT("Particles.Velocity"), TEXT("OutVelocity"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.Position"), TEXT("OutPosition"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.SiteLoc"), TEXT("OutSiteLoc"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.SiteExt"), TEXT("OutSiteExt"), FNiagaraTypeDefinition::GetVec3Def()},
	};
	return CreateScratchPadHlslModule(System, FName(TEXT("MurimSourceContainmentSpawn")), SpawnHlsl, Inputs, Outputs);
}

UNiagaraScript* CreateSourceContainmentUpdateModule(UNiagaraSystem* System)
{
	// Each particle records its assigned SiteLoc/SiteExt at spawn, so Update tests only 1 AABB
	// with zero DataInterface loads instead of scanning all 64 site slots every frame.
	const FString UpdateHlsl =
	    TEXT("bool bHasBounds = (SiteExt.x > 1.0) && (SiteExt.y > 1.0) && (SiteExt.z > 1.0);\n"
		     "float3 Delta = abs(ParticlePos - SiteLoc);\n"
		     "bool bOutside = (Delta.x > SiteExt.x) || (Delta.y > SiteExt.y) || (Delta.z > SiteExt.z);\n"
		     "OutAlive = InAlive && !(bHasBounds && bOutside);\n"
		     "OutVelocity = (SimulationSpeed <= 0.0001) ? float3(0.0, 0.0, 0.0) : ParticleVel;\n");

	const TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("Particles.Position"), TEXT("ParticlePos"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.Velocity"), TEXT("ParticleVel"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.SiteLoc"), TEXT("SiteLoc"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.SiteExt"), TEXT("SiteExt"), FNiagaraTypeDefinition::GetVec3Def()},
	    {MurimNiagaraParams::SimulationSpeed, TEXT("SimulationSpeed"), FNiagaraTypeDefinition::GetFloatDef()},
	    {TEXT("DataInstance.Alive"), TEXT("InAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	};
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("DataInstance.Alive"), TEXT("OutAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	    {TEXT("Particles.Velocity"), TEXT("OutVelocity"), FNiagaraTypeDefinition::GetVec3Def()},
	};
	return CreateScratchPadHlslModule(System, FName(TEXT("MurimSourceContainmentUpdate")), UpdateHlsl, Inputs, Outputs);
}

UNiagaraScript* CreateSourceContainmentModule(UNiagaraSystem* System, bool bIsSpawnStage, const FVector3f& BoxHalf)
{
	return bIsSpawnStage ? CreateSourceContainmentSpawnModule(System, BoxHalf)
	                     : CreateSourceContainmentUpdateModule(System);
}

void AttachModuleToSpawnAndUpdate(UNiagaraSystem* System, FName EmitterName, UNiagaraScript* SpawnModuleScript,
                                  UNiagaraScript* UpdateModuleScript, FNiagaraExternalEditContext& Context)
{
	if (SpawnModuleScript)
	{
		FNiagaraExt_ModuleTopology SpawnTopo;
		FNiagaraExt_StackItemReference SpawnRef(System, EmitterName, TEXT("ParticleSpawnScript"));
		UNiagaraExternalEditUtilities::AddModule(SpawnRef, SpawnModuleScript, SpawnTopo, Context);
	}
	if (UpdateModuleScript)
	{
		FNiagaraExt_ModuleTopology UpdateTopo;
		FNiagaraExt_StackItemReference UpdateRef(System, EmitterName, TEXT("ParticleUpdateScript"));
		UNiagaraExternalEditUtilities::AddModule(UpdateRef, UpdateModuleScript, UpdateTopo, Context);
	}
}

bool IsOutdoorWeatherKind(EMurimWeatherVfxKind Kind)
{
	return Kind == EMurimWeatherVfxKind::Mist || Kind == EMurimWeatherVfxKind::RainWithRipples ||
	       Kind == EMurimWeatherVfxKind::RainOnly || Kind == EMurimWeatherVfxKind::Snow ||
	       Kind == EMurimWeatherVfxKind::AutumnLeaves2x2SubUV ||
	       Kind == EMurimWeatherVfxKind::BlossomPetals2x2SubUV || Kind == EMurimWeatherVfxKind::SunlitMotes ||
	       Kind == EMurimWeatherVfxKind::Fireflies || Kind == EMurimWeatherVfxKind::WindGustStreaks;
}

/** What every emitter of one system shares. Enum switches replace the edit context, so it is held by reference. */
struct FEmitterBuild
{
	UNiagaraSystem* System = nullptr;
	UNiagaraEmitter* Template = nullptr;
	TUniquePtr<FNiagaraExternalEditContext>& ContextPtr;
	/** Optional modules appended to the particle spawn and update stacks. */
	UNiagaraScript* SpawnPostModule = nullptr;
	UNiagaraScript* UpdatePostModule = nullptr;
};

void BuildEmitterFromRecipe(const FEmitterBuild& Build, const FEmitterRecipe& Recipe, UMaterialInterface* Material)
{
	FNiagaraExt_EmitterTopology EmitterTopo;
	UNiagaraExternalEditUtilities::AddEmitter(Build.Template, Recipe.EmitterName, EmitterTopo, *Build.ContextPtr);
	ConfigureSpawnModules(Build.System, Recipe, Build.ContextPtr);
	ConfigureUpdateModules(Build.System, Recipe, Build.ContextPtr);
	AttachModuleToSpawnAndUpdate(Build.System, Recipe.EmitterName, Build.SpawnPostModule, Build.UpdatePostModule,
	                             *Build.ContextPtr);
	ConfigureEmitterPropertiesAndRenderer(Build.System, Recipe, Material);
}

FEmitterRecipe MakeMistRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("ValleyMist");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 12.0f;
	R.LifetimeMax = 18.0f;
	R.SpawnRate = FMath::Min(26.0f, static_cast<float>(MaxParticles) / 18.0f);
	R.SpriteSize = FVector2f(3200.0f, 1100.0f);
	R.BoxSize = FVector3f(18000.0f, 16000.0f, 1800.0f);
	R.BaseVelocity = FVector3f(18.0f, 10.0f, 2.0f);
	R.WindScale = 110.0f;
	R.CurlStrength = 38.0f;
	R.CurlFrequency = 0.04f;
	R.BaseColor = FLinearColor(0.88f, 0.92f, 0.97f, 0.34f);
	return R;
}

FEmitterRecipe MakeRainRecipe(int32 MaxParticles, bool bSecondaryRipples)
{
	FEmitterRecipe R;
	R.MaxParticles = MaxParticles;
	if (!bSecondaryRipples)
	{
		R.EmitterName = TEXT("RainStreaks");
		R.LifetimeMin = 0.95f;
		R.LifetimeMax = 1.25f;
		R.SpawnRate = FMath::Min(2300.0f, static_cast<float>(MaxParticles) / 1.45f);
		R.SpriteSize = FVector2f(14.0f, 340.0f);
		R.BoxSize = FVector3f(5000.0f, 5000.0f, 500.0f);
		R.BoxOffset = FVector3f(0.0f, 0.0f, -350.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, -2100.0f);
		R.WindScale = 860.0f;
		R.WindDrag = 3.5f;
		R.BaseColor = FLinearColor(1.45f, 1.58f, 1.72f, 0.88f);
		R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
		return R;
	}
	R.EmitterName = TEXT("SplashRipples");
	R.LifetimeMin = 0.35f;
	R.LifetimeMax = 0.70f;
	R.SpawnRate = FMath::Min(900.0f, static_cast<float>(MaxParticles) / 1.7f);
	R.SpriteSize = FVector2f(36.0f, 36.0f);
	R.BoxSize = FVector3f(4800.0f, 4800.0f, 40.0f);
	R.BoxOffset = FVector3f::ZeroVector;
	R.BaseVelocity = FVector3f::ZeroVector;
	R.BaseColor = FLinearColor(2.40f, 2.75f, 3.10f, 0.90f);
	R.Alignment = ENiagaraSpriteAlignment::CustomAlignment;
	R.FacingMode = ENiagaraSpriteFacingMode::CustomFacingVector;
	R.bHorizontalFlat = true;
	R.bSnapToLandscape = true;
	R.LandscapeHeightOffset = 4.0f;
	R.bExpandSize = true;
	return R;
}

FEmitterRecipe MakeSnowRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("Snowflakes");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 5.5f;
	R.LifetimeMax = 7.5f;
	R.SpawnRate = FMath::Min(500.0f, static_cast<float>(MaxParticles) / 7.8f);
	R.SpriteSize = FVector2f(38.0f, 38.0f);
	R.BoxSize = FVector3f(5000.0f, 5000.0f, 450.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, -210.0f);
	R.WindScale = 260.0f;
	R.WindDrag = 1.5f;
	R.CurlStrength = 85.0f;
	R.CurlFrequency = 0.35f;
	R.BaseColor = FLinearColor(1.38f, 1.44f, 1.52f, 0.96f);
	return R;
}

FEmitterRecipe MakeLeavesRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("AutumnLeaves");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 6.0f;
	R.LifetimeMax = 8.0f;
	R.SpawnRate = FMath::Min(150.0f, static_cast<float>(MaxParticles) / 7.0f);
	R.SpriteSize = FVector2f(32.0f, 32.0f);
	R.BoxSize = FVector3f(3600.0f, 3600.0f, 300.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, -125.0f);
	R.WindScale = 280.0f;
	R.CurlStrength = 95.0f;
	R.CurlFrequency = 0.45f;
	R.BaseColor = FLinearColor(1.0f, 0.72f, 0.38f, 0.95f);
	R.SubImageSize = FVector2D(2.0, 2.0);
	R.Alignment = ENiagaraSpriteAlignment::CustomAlignment;
	R.FacingMode = ENiagaraSpriteFacingMode::CustomFacingVector;
	R.bEnableSubUV = true;
	R.bRandomizeSubUV = true;
	R.bCurlBankedFacing = true;
	return R;
}

FEmitterRecipe MakeBlossomPetalsRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("BlossomPetals");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 7.5f;
	R.LifetimeMax = 11.0f;
	R.SpawnRate = FMath::Min(85.0f, static_cast<float>(MaxParticles) / 9.5f);
	R.SpriteSize = FVector2f(18.0f, 18.0f);
	R.BoxSize = FVector3f(5200.0f, 5200.0f, 450.0f);
	R.BaseVelocity = FVector3f(22.0f, 14.0f, -52.0f);
	R.WindScale = 240.0f;
	R.CurlStrength = 85.0f;
	R.CurlFrequency = 0.32f;
	R.BaseColor = FLinearColor(1.00f, 0.80f, 0.84f, 0.90f);
	R.SubImageSize = FVector2D(2.0, 2.0);
	R.Alignment = ENiagaraSpriteAlignment::CustomAlignment;
	R.FacingMode = ENiagaraSpriteFacingMode::CustomFacingVector;
	R.bEnableSubUV = true;
	R.bRandomizeSubUV = true;
	R.bCurlBankedFacing = true;
	return R;
}

FEmitterRecipe MakeSunlitMotesRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SunlitMotes");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 6.0f;
	R.LifetimeMax = 10.0f;
	R.SpawnRate = FMath::Min(75.0f, static_cast<float>(MaxParticles) / 8.0f);
	R.SpriteSize = FVector2f(14.0f, 14.0f);
	R.BoxSize = FVector3f(4800.0f, 4800.0f, 650.0f);
	R.BaseVelocity = FVector3f(6.0f, 4.0f, 10.0f);
	R.WindScale = 65.0f;
	R.CurlStrength = 48.0f;
	R.CurlFrequency = 0.25f;
	R.BaseColor = FLinearColor(1.00f, 0.93f, 0.72f, 0.55f);
	return R;
}

FEmitterRecipe MakeFirefliesRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("Fireflies");
	R.MaxParticles = MaxParticles;
	R.LifetimeMin = 4.5f;
	R.LifetimeMax = 7.5f;
	R.SpawnRate = FMath::Min(58.0f, static_cast<float>(MaxParticles) / 7.5f);
	R.SpriteSize = FVector2f(36.0f, 36.0f);
	R.BoxSize = FVector3f(4600.0f, 4200.0f, 260.0f);
	R.BoxOffset = FVector3f(-1400.0f, 2200.0f, 15.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 12.0f);
	R.WindScale = 45.0f;
	R.CurlStrength = 75.0f;
	R.CurlFrequency = 0.52f;
	R.BaseColor = FLinearColor(2.80f, 1.95f, 0.55f, 1.0f);
	return R;
}

FEmitterRecipe MakeWindGustLeadersRecipe()
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("WindGustLeaders");
	R.MaxParticles = 14;
	R.LifetimeMin = 1.6f;
	R.LifetimeMax = 2.2f;
	R.SpawnRate = 4.2f;
	R.SpriteSize = FVector2f(8.0f, 8.0f);
	R.BoxSize = FVector3f(5200.0f, 5200.0f, 340.0f);
	R.BoxOffset = FVector3f(-600.0f, -350.0f, -220.0f);
	R.BaseVelocity = FVector3f(760.0f, 440.0f, 0.0f);
	R.WindScale = 520.0f;
	R.CurlStrength = 12.0f;
	R.CurlFrequency = 0.08f;
	R.BaseColor = FLinearColor(0.84f, 0.90f, 0.95f, 0.0f);
	R.bUseGpuSim = true;
	return R;
}

FEmitterRecipe MakeWindGustStreaksRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("WindGustStreaks");
	R.MaxParticles = FMath::Clamp(MaxParticles, 16, 220);
	R.LifetimeMin = 0.90f;
	R.LifetimeMax = 1.15f;
	R.SpawnRate = FMath::Min(95.0f, static_cast<float>(R.MaxParticles) * 0.45f);
	R.BaseVelocity = FVector3f(760.0f, 440.0f, 0.0f);
	R.WindScale = 520.0f;
	R.CurlStrength = 12.0f;
	R.CurlFrequency = 0.08f;
	R.RibbonWidth = 18.0f;
	R.BaseColor = FLinearColor(0.84f, 0.90f, 0.95f, 0.14f);
	R.bUseRibbonRenderer = true;
	R.bUseGpuSim = true;
	return R;
}

void ConfigureInfiniteEmitterLooping(UNiagaraSystem* System, FName EmitterName,
                                     TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	FNiagaraExt_ModuleTopology StateTopo;
	const FName StateMod =
	    EnsureModuleInStack(System,
		                    {EmitterName, TEXT("EmitterUpdateScript"),
		                     TEXT("/Niagara/Modules/Emitter/EmitterState.EmitterState"), TEXT("EmitterState")},
		                    *ContextPtr, StateTopo);
	if (StateMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference StateRef(System, EmitterName, TEXT("EmitterUpdateScript"), StateMod);
	SetInputEnumByName(StateRef, TEXT("Life Cycle Mode"), TEXT("Self"), *ContextPtr);
	RebuildEditContextAfterSwitch(System, ContextPtr, StateRef, StateTopo);
	SetInputEnumByName(StateRef, TEXT("Loop Behavior"), TEXT("Infinite"), *ContextPtr);
	RebuildEditContextAfterSwitch(System, ContextPtr, StateRef, StateTopo);
	FName DurationModeInput;
	if (FindEditableInputName(StateTopo, {TEXT("Loop Duration Mode")}, DurationModeInput))
	{
		SetInputEnumByName(StateRef, DurationModeInput, TEXT("Infinite"), *ContextPtr);
	}
}

void ConfigureInfiniteSystemLooping(UNiagaraSystem* System, TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	FNiagaraExt_ScriptStackTopology SysTopo;
	FNiagaraExt_StackItemReference SysScriptRef(System, NAME_None, TEXT("SystemUpdateScript"));
	UNiagaraExternalEditUtilities::GetScriptStackTopology(SysScriptRef, SysTopo, *ContextPtr);
	for (const FNiagaraExt_ModuleTopology& Mod : SysTopo.Modules)
	{
		if (Mod.ModuleName.ToString().StartsWith(TEXT("SystemState"), ESearchCase::IgnoreCase))
		{
			FNiagaraExt_StackItemReference SysStateRef(System, NAME_None, TEXT("SystemUpdateScript"), Mod.ModuleName);
			SetInputEnumByName(SysStateRef, TEXT("Loop Behavior"), TEXT("Infinite"), *ContextPtr);
			return;
		}
	}
}

void ConfigureWindRibbonWidthTaper(UNiagaraSystem* System, FName EmitterName,
                                   TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	FNiagaraExt_ModuleTopology WidthTopo;
	const FName WidthMod = EnsureModuleInStack(System,
	                                           {EmitterName, TEXT("ParticleUpdateScript"),
	                                            TEXT("/Niagara/Modules/Ribbons/ScaleRibbonWidth.ScaleRibbonWidth"),
	                                            TEXT("ScaleRibbonWidth")},
	                                           *ContextPtr, WidthTopo);
	if (WidthMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference WidthRef(System, EmitterName, TEXT("ParticleUpdateScript"), WidthMod);
	SetHlslExpressionInput(WidthRef, WidthTopo, {TEXT("Ribbon Width Scale")},
	                       TEXT("0.15 + 0.85 * sin(clamp(Particles.NormalizedAge, 0.0, 1.0) * 3.14159265)"),
	                       *ContextPtr);
}

void ConfigureWindRibbonAlphaTaper(UNiagaraSystem* System, FName EmitterName,
                                   TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	FNiagaraExt_ModuleTopology ColorTopo;
	const FName ColorMod =
	    EnsureModuleInStack(System,
		                    {EmitterName, TEXT("ParticleUpdateScript"),
		                     TEXT("/Niagara/Modules/Update/Color/ScaleColor.ScaleColor"), TEXT("ScaleColor")},
		                    *ContextPtr, ColorTopo);
	if (ColorMod.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference ColorRef(System, EmitterName, TEXT("ParticleUpdateScript"), ColorMod);
	FName AlphaInput;
	if (!FindEditableInputName(ColorTopo, {TEXT("Scale Alpha"), TEXT("ScaleA")}, AlphaInput))
	{
		for (const FNiagaraExt_StackInputTopology& In : ColorTopo.Inputs)
		{
			if (In.bIsVisible && In.bIsEditable && In.Name.ToString().Contains(TEXT("Mode"), ESearchCase::IgnoreCase))
			{
				SetInputEnumByName(ColorRef, In.Name, TEXT("RGB and Alpha Separately"), *ContextPtr);
				RebuildEditContextAfterSwitch(System, ContextPtr, ColorRef, ColorTopo);
				break;
			}
		}
	}
	if (!FindEditableInputName(ColorTopo, {TEXT("Scale Alpha"), TEXT("ScaleA")}, AlphaInput))
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Scale Alpha input unavailable on %s::ScaleColor."),
		       *EmitterName.ToString());
		return;
	}
	SetHlslExpressionInput(ColorRef, ColorTopo, {TEXT("Scale Alpha"), TEXT("ScaleA")},
	                       TEXT("sin(clamp(Particles.NormalizedAge, 0.0, 1.0) * 3.14159265)"), *ContextPtr);
}

void ConfigureWindRibbonTaper(UNiagaraSystem* System, FName EmitterName,
                              TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
{
	ConfigureWindRibbonWidthTaper(System, EmitterName, ContextPtr);
	ConfigureWindRibbonAlphaTaper(System, EmitterName, ContextPtr);
}

UNiagaraScript* CreateAttachToWindLeaderModule(UNiagaraSystem* System)
{
	const FString AttachHlsl =
	    TEXT("int NumLeaders;\n"
		     "LeaderReader.GetNumParticles(NumLeaders);\n"
		     "int SafeCount = max(NumLeaders, 1);\n"
		     "int PickIdx = (NumLeaders > 0) ? (abs(TotalSpawned + ExecIdx) % SafeCount) : 0;\n"
		     "bool bValidPos;\n"
		     "float3 LeaderPos;\n"
		     "LeaderReader.GetPositionByIndex<Attribute=\"Position\">(PickIdx, bValidPos, LeaderPos);\n"
		     "bool bValidID;\n"
		     "NiagaraID LeaderID;\n"
		     "LeaderReader.GetIDByIndex<Attribute=\"ID\">(PickIdx, bValidID, LeaderID);\n"
		     "bool bOk = (NumLeaders > 0) && bValidPos && bValidID;\n"
		     "OutPosition = bOk ? LeaderPos : ParticlePos;\n"
		     "OutRibbonID.Index = bOk ? LeaderID.Index : -1;\n"
		     "OutRibbonID.AcquireTag = bOk ? LeaderID.AcquireTag : 0;\n"
		     "OutRibbonLinkOrder = EngineTime;\n");

	const TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("Particles.Position"), TEXT("ParticlePos"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Engine.Time"), TEXT("EngineTime"), FNiagaraTypeDefinition::GetFloatDef()},
	    {TEXT("Engine.ExecIndex"), TEXT("ExecIdx"), FNiagaraTypeDefinition::GetIntDef()},
	    {TEXT("Engine.Emitter.TotalSpawnedParticles"), TEXT("TotalSpawned"), FNiagaraTypeDefinition::GetIntDef()},
	    {TEXT("Module.LeaderReader"), TEXT("LeaderReader"),
		 FNiagaraTypeDefinition(UNiagaraDataInterfaceParticleRead::StaticClass())},
	};
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("Particles.Position"), TEXT("OutPosition"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.RibbonID"), TEXT("OutRibbonID"), FNiagaraTypeDefinition::GetIDDef()},
	    {TEXT("Particles.RibbonLinkOrder"), TEXT("OutRibbonLinkOrder"), FNiagaraTypeDefinition::GetFloatDef()},
	};
	return CreateScratchPadHlslModule(System, FName(TEXT("MurimAttachToWindLeader")), AttachHlsl, Inputs, Outputs);
}

UNiagaraScript* CreateWindTrailValidateUpdateModule(UNiagaraSystem* System)
{
	const FString ValidateHlsl = TEXT("OutAlive = InAlive && (InRibbonID.Index >= 0);\n");
	const TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("DataInstance.Alive"), TEXT("InAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	    {TEXT("Particles.RibbonID"), TEXT("InRibbonID"), FNiagaraTypeDefinition::GetIDDef()},
	};
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("DataInstance.Alive"), TEXT("OutAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	};
	return CreateScratchPadHlslModule(System, FName(TEXT("MurimWindTrailValidateUpdate")), ValidateHlsl, Inputs,
	                                  Outputs);
}

void ConfigureWindLeaderReaderBinding(UNiagaraSystem* System, FName TrailEmitterName, FName AttachModName,
                                      FName LeaderEmitterName, FNiagaraExternalEditContext& Context)
{
	if (AttachModName.IsNone())
	{
		return;
	}
	FNiagaraExt_StackItemReference ModRef(System, TrailEmitterName, TEXT("ParticleSpawnScript"), AttachModName);
	FNiagaraExt_ModuleTopology ModTopo;
	UNiagaraExternalEditUtilities::GetModuleTopology(ModRef, ModTopo, Context);
	FName ReaderInputName;
	if (!FindEditableInputName(ModTopo, {TEXT("LeaderReader"), TEXT("Module.LeaderReader")}, ReaderInputName))
	{
		UE_LOG(LogMurimVfxBuilder, Warning, TEXT("LeaderReader input missing on %s::%s."), *TrailEmitterName.ToString(),
		       *AttachModName.ToString());
		return;
	}
	FNiagaraExt_StackItemReference InputRef = ModRef;
	InputRef.InputNameStack.Add(ReaderInputName);
	FNiagaraExt_StackInputValue ReaderVal;
	ReaderVal.InitializeAs<FNiagaraExt_StackInputData_DataInterface>().PropertyValues = FString::Printf(
	    TEXT("{\"EmitterBinding\":{\"BindingMode\":\"Other\",\"EmitterName\":\"%s\"}}"), *LeaderEmitterName.ToString());
	UNiagaraExternalEditUtilities::SetStackInputData(InputRef, ReaderVal, Context);
}

void BuildWindGustRibbonSystem(const FEmitterBuild& Build, UMaterialInterface* Material, int32 MaxParticles)
{
	UNiagaraSystem* const System = Build.System;
	TUniquePtr<FNiagaraExternalEditContext>& ContextPtr = Build.ContextPtr;
	ConfigureInfiniteSystemLooping(System, ContextPtr);

	const FEmitterRecipe LeaderRecipe = MakeWindGustLeadersRecipe();
	FNiagaraExt_EmitterTopology LeaderTopo;
	UNiagaraExternalEditUtilities::AddEmitter(Build.Template, LeaderRecipe.EmitterName, LeaderTopo, *ContextPtr);
	ConfigureInfiniteEmitterLooping(System, LeaderRecipe.EmitterName, ContextPtr);
	ConfigureSpawnModules(System, LeaderRecipe, ContextPtr, true);
	ConfigureUpdateModules(System, LeaderRecipe, ContextPtr);
	AttachModuleToSpawnAndUpdate(System, LeaderRecipe.EmitterName, Build.SpawnPostModule, Build.UpdatePostModule,
	                             *ContextPtr);
	ConfigureEmitterPropertiesAndRenderer(System, LeaderRecipe, nullptr, true);

	const FEmitterRecipe TrailRecipe = MakeWindGustStreaksRecipe(MaxParticles);
	FNiagaraExt_EmitterTopology TrailTopo;
	UNiagaraExternalEditUtilities::AddEmitter(Build.Template, TrailRecipe.EmitterName, TrailTopo, *ContextPtr);
	ConfigureInfiniteEmitterLooping(System, TrailRecipe.EmitterName, ContextPtr);
	ConfigureEmitterSpawnRate(System, TrailRecipe.EmitterName, TrailRecipe.SpawnRate, *ContextPtr);

	ConfigureInitializeParticle(System, TrailRecipe, ContextPtr);
	UNiagaraScript* AttachLeaderModule = CreateAttachToWindLeaderModule(System);
	UNiagaraScript* ValidateTrailModule = CreateWindTrailValidateUpdateModule(System);
	if (AttachLeaderModule)
	{
		FNiagaraExt_ModuleTopology AttachTopo;
		FNiagaraExt_StackItemReference SpawnRef(System, TrailRecipe.EmitterName, TEXT("ParticleSpawnScript"));
		UNiagaraExternalEditUtilities::AddModule(SpawnRef, AttachLeaderModule, AttachTopo, *ContextPtr);
		ConfigureWindLeaderReaderBinding(System, TrailRecipe.EmitterName, AttachTopo.ModuleName,
		                                 LeaderRecipe.EmitterName, *ContextPtr);
	}
	ConfigureWindRibbonTaper(System, TrailRecipe.EmitterName, ContextPtr);
	AttachModuleToSpawnAndUpdate(System, TrailRecipe.EmitterName, Build.SpawnPostModule, Build.UpdatePostModule,
	                             *ContextPtr);
	if (ValidateTrailModule)
	{
		FNiagaraExt_ModuleTopology ValTopo;
		FNiagaraExt_StackItemReference UpdateRef(System, TrailRecipe.EmitterName, TEXT("ParticleUpdateScript"));
		UNiagaraExternalEditUtilities::AddModule(UpdateRef, ValidateTrailModule, ValTopo, *ContextPtr);
	}
	ConfigureEmitterPropertiesAndRenderer(System, TrailRecipe, Material, false);
}

FEmitterRecipe MakeHearthFlameRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("HearthFlame");
	R.MaxParticles = FMath::Min(MaxParticles, 128);
	R.LifetimeMin = 0.75f;
	R.LifetimeMax = 1.25f;
	R.SpawnRate = FMath::Min(28.0f, static_cast<float>(MaxParticles));
	R.SpriteSize = FVector2f(42.0f, 56.0f);
	R.BoxSize = FVector3f(32.0f, 32.0f, 16.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 65.0f);
	R.WindScale = 12.0f;
	R.CurlStrength = 28.0f;
	R.CurlFrequency = 1.1f;
	R.BaseColor = FLinearColor(2.40f, 1.35f, 0.42f, 0.92f);
	R.SubImageSize = FVector2D(4.0, 4.0);
	R.bEnableSubUV = true;
	R.bRandomizeSubUV = true;
	return R;
}

FEmitterRecipe MakeBeaconFlameRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("BeaconFlame");
	R.MaxParticles = FMath::Min(MaxParticles, 256);
	R.LifetimeMin = 0.90f;
	R.LifetimeMax = 1.60f;
	R.SpawnRate = FMath::Min(48.0f, static_cast<float>(MaxParticles));
	R.SpriteSize = FVector2f(115.0f, 155.0f);
	R.BoxSize = FVector3f(72.0f, 72.0f, 24.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 125.0f);
	R.WindScale = 45.0f;
	R.CurlStrength = 55.0f;
	R.CurlFrequency = 0.85f;
	R.BaseColor = FLinearColor(2.90f, 1.55f, 0.48f, 0.95f);
	R.SubImageSize = FVector2D(4.0, 4.0);
	R.bEnableSubUV = true;
	R.bRandomizeSubUV = true;
	return R;
}

FEmitterRecipe MakeSJFloatersRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Floaters");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.20f, 4.0f, 80.0f);
	R.LifetimeMin = 5.0f;
	R.LifetimeMax = 9.0f;
	R.SpriteSize = FVector2f(14.0f, 14.0f);
	R.BoxSize = FVector3f(900.0f, 900.0f, 4.0f);
	R.BaseVelocity = FVector3f(40.0f, 0.0f, 0.0f);
	R.WindScale = 25.0f;
	R.CurlStrength = 8.0f;
	R.CurlFrequency = 0.25f;
	R.BaseColor = FLinearColor(0.56f, 0.44f, 0.26f, 0.90f);
	R.bHorizontalFlat = true;
	return R;
}

FEmitterRecipe MakeSJChimneyRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Chimney");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.28f, 6.0f, 90.0f);
	R.LifetimeMin = 3.2f;
	R.LifetimeMax = 5.5f;
	R.SpriteSize = FVector2f(42.0f, 42.0f);
	R.BoxSize = FVector3f(36.0f, 36.0f, 16.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 85.0f);
	R.WindScale = 120.0f;
	R.CurlStrength = 26.0f;
	R.CurlFrequency = 0.45f;
	R.BaseColor = FLinearColor(0.76f, 0.78f, 0.80f, 0.42f);
	R.bExpandSize = true;
	return R;
}

FEmitterRecipe MakeSJCookingRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Cooking");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.35f, 8.0f, 96.0f);
	R.LifetimeMin = 1.6f;
	R.LifetimeMax = 2.8f;
	R.SpriteSize = FVector2f(22.0f, 22.0f);
	R.BoxSize = FVector3f(44.0f, 44.0f, 12.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 54.0f);
	R.WindScale = 30.0f;
	R.CurlStrength = 18.0f;
	R.CurlFrequency = 0.8f;
	R.BaseColor = FLinearColor(0.92f, 0.91f, 0.88f, 0.38f);
	R.bExpandSize = true;
	return R;
}

FEmitterRecipe MakeSJIncenseRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Incense");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.30f, 5.0f, 64.0f);
	R.LifetimeMin = 2.4f;
	R.LifetimeMax = 4.0f;
	R.SpriteSize = FVector2f(10.0f, 10.0f);
	R.BoxSize = FVector3f(14.0f, 14.0f, 8.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 32.0f);
	R.WindScale = 14.0f;
	R.CurlStrength = 14.0f;
	R.CurlFrequency = 1.1f;
	R.BaseColor = FLinearColor(0.84f, 0.86f, 0.90f, 0.34f);
	R.bExpandSize = true;
	return R;
}

FEmitterRecipe MakeSJDustRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Dust");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.25f, 6.0f, 100.0f);
	R.LifetimeMin = 3.5f;
	R.LifetimeMax = 6.5f;
	R.SpriteSize = FVector2f(4.5f, 4.5f);
	R.BoxSize = FVector3f(360.0f, 360.0f, 240.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 4.0f);
	R.WindScale = 10.0f;
	R.CurlStrength = 12.0f;
	R.CurlFrequency = 0.6f;
	R.BaseColor = FLinearColor(0.98f, 0.93f, 0.80f, 0.36f);
	return R;
}

FEmitterRecipe MakeSJDripRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Drip");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.55f, 10.0f, 180.0f);
	R.LifetimeMin = 0.7f;
	R.LifetimeMax = 1.2f;
	R.SpriteSize = FVector2f(3.0f, 22.0f);
	R.BoxSize = FVector3f(280.0f, 24.0f, 8.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, -420.0f);
	R.WindScale = 35.0f;
	R.BaseColor = FLinearColor(0.80f, 0.86f, 0.92f, 0.62f);
	R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
	return R;
}

FEmitterRecipe MakeSJDrainRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Drain");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.45f, 8.0f, 140.0f);
	R.LifetimeMin = 0.9f;
	R.LifetimeMax = 1.6f;
	R.SpriteSize = FVector2f(10.0f, 28.0f);
	R.BoxSize = FVector3f(32.0f, 32.0f, 12.0f);
	R.BaseVelocity = FVector3f(90.0f, 0.0f, -180.0f);
	R.WindScale = 20.0f;
	R.BaseColor = FLinearColor(0.76f, 0.83f, 0.90f, 0.66f);
	R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
	return R;
}

FEmitterRecipe MakeSJSplashRecipe(int32 MaxParticles)
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_Splash");
	R.MaxParticles = MaxParticles;
	R.SpawnRate = FMath::Clamp(static_cast<float>(MaxParticles) * 0.70f, 12.0f, 220.0f);
	R.LifetimeMin = 0.25f;
	R.LifetimeMax = 0.55f;
	R.SpriteSize = FVector2f(16.0f, 16.0f);
	R.BoxSize = FVector3f(320.0f, 320.0f, 10.0f);
	R.BaseVelocity = FVector3f(0.0f, 0.0f, 65.0f);
	R.WindScale = 15.0f;
	R.CurlStrength = 22.0f;
	R.CurlFrequency = 1.6f;
	R.BaseColor = FLinearColor(0.84f, 0.90f, 0.95f, 0.54f);
	R.bExpandSize = true;
	return R;
}

FEmitterRecipe MakeWeatherRecipe(EMurimWeatherVfxKind Kind, int32 MaxParticles, bool bSecondaryRipples)
{
	if (Kind == EMurimWeatherVfxKind::RainWithRipples || Kind == EMurimWeatherVfxKind::RainOnly)
	{
		return MakeRainRecipe(MaxParticles, bSecondaryRipples);
	}
	struct FRecipeEntry
	{
		EMurimWeatherVfxKind Kind;
		FEmitterRecipe (*Make)(int32 MaxParticles);
	};
	static constexpr FRecipeEntry RecipeTable[] = {
	    {EMurimWeatherVfxKind::Mist, &MakeMistRecipe},
	    {EMurimWeatherVfxKind::Snow, &MakeSnowRecipe},
	    {EMurimWeatherVfxKind::AutumnLeaves2x2SubUV, &MakeLeavesRecipe},
	    {EMurimWeatherVfxKind::BlossomPetals2x2SubUV, &MakeBlossomPetalsRecipe},
	    {EMurimWeatherVfxKind::SunlitMotes, &MakeSunlitMotesRecipe},
	    {EMurimWeatherVfxKind::Fireflies, &MakeFirefliesRecipe},
	    {EMurimWeatherVfxKind::WindGustStreaks, &MakeWindGustStreaksRecipe},
	    {EMurimWeatherVfxKind::HearthFlame, &MakeHearthFlameRecipe},
	    {EMurimWeatherVfxKind::BeaconFlame, &MakeBeaconFlameRecipe},
	    {EMurimWeatherVfxKind::SJ_Floaters, &MakeSJFloatersRecipe},
	    {EMurimWeatherVfxKind::SJ_Chimney, &MakeSJChimneyRecipe},
	    {EMurimWeatherVfxKind::SJ_Cooking, &MakeSJCookingRecipe},
	    {EMurimWeatherVfxKind::SJ_Incense, &MakeSJIncenseRecipe},
	    {EMurimWeatherVfxKind::SJ_Dust, &MakeSJDustRecipe},
	    {EMurimWeatherVfxKind::SJ_Drip, &MakeSJDripRecipe},
	    {EMurimWeatherVfxKind::SJ_Drain, &MakeSJDrainRecipe},
	    {EMurimWeatherVfxKind::SJ_Splash, &MakeSJSplashRecipe},
	};
	for (const FRecipeEntry& Entry : RecipeTable)
	{
		if (Entry.Kind == Kind)
		{
			return Entry.Make(MaxParticles);
		}
	}
	return MakeLeavesRecipe(MaxParticles);
}

bool IsShuangjinLocalKind(EMurimWeatherVfxKind Kind)
{
	return Kind == EMurimWeatherVfxKind::SJ_Floaters || Kind == EMurimWeatherVfxKind::SJ_Chimney ||
	       Kind == EMurimWeatherVfxKind::SJ_Cooking || Kind == EMurimWeatherVfxKind::SJ_Incense ||
	       Kind == EMurimWeatherVfxKind::SJ_Dust || Kind == EMurimWeatherVfxKind::SJ_Drip ||
	       Kind == EMurimWeatherVfxKind::SJ_Drain || Kind == EMurimWeatherVfxKind::SJ_Splash;
}

// Evaluate the same free fall on spawn and update, from the lip to the paving 1 m below (walls.py bank_wall).
// A stable ID shares the stream evenly across the outlets, even at reduced runoff. Niagara age freezes with
// the clock. The batch stays in world space.
UNiagaraScript* CreateBankRunoffModule(UNiagaraSystem* System, bool bSpawn)
{
	TArray<FCustomHlslPinSpec> Inputs = {
	    {TEXT("Particles.UniqueID"), TEXT("DropID"), FNiagaraTypeDefinition::GetIntDef()},
	    {MurimNiagaraParams::SourceLocations, TEXT("SourceLocations"),
	     FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayPosition::StaticClass())},
	    {MurimNiagaraParams::SourceExtents, TEXT("SourceExtents"),
	     FNiagaraTypeDefinition(UNiagaraDataInterfaceArrayFloat3::StaticClass())},
	};
	if (!bSpawn)
	{
		Inputs.Add({TEXT("Particles.Age"), TEXT("AgeSec"), FNiagaraTypeDefinition::GetFloatDef()});
		Inputs.Add({TEXT("DataInstance.Alive"), TEXT("InAlive"), FNiagaraTypeDefinition::GetBoolDef()});
	}
	const TArray<FCustomHlslPinSpec> Outputs = {
	    {TEXT("DataInstance.Alive"), TEXT("OutAlive"), FNiagaraTypeDefinition::GetBoolDef()},
	    {TEXT("Particles.Position"), TEXT("OutPosition"), FNiagaraTypeDefinition::GetPositionDef()},
	    {TEXT("Particles.Velocity"), TEXT("OutVelocity"), FNiagaraTypeDefinition::GetVec3Def()},
	    {TEXT("Particles.Color"), TEXT("OutColor"), FNiagaraTypeDefinition::GetColorDef()},
	    {TEXT("Particles.SpriteSize"), TEXT("OutSize"), FNiagaraTypeDefinition::GetVec2Def()},
	};

	// walls.py bank_wall: the channel has a 21 cm opening. Its source lies 2 cm beyond the edge and
	// 5.5 cm below the tray top. The top of the first translucent bead overlaps the wet lip.
	FString Code = bSpawn ? TEXT("float T = 0.0;\nbool Alive = true;\n")
	                      : TEXT("float T = AgeSec;\nbool Alive = InAlive;\n");
	Code += TEXT("int L, E;\n"
	             "SourceLocations.Length(L);\n"
	             "SourceExtents.Length(E);\n"
	             "int Count = min(L, E);\n"
	             "int Site = abs(DropID % max(Count, 1));\n"
	             "float3 Mouth, HalfBox;\n"
	             "SourceLocations.Get(Site, Mouth);\n"
	             "SourceExtents.Get(Site, HalfBox);\n"
	             "float2 Outward = normalize(float2(-3.0, -2.0));\n"
	             "float2 Across = float2(-Outward.y, Outward.x);\n"
	             "float Seed = frac(float(DropID % 997) * 0.618034);\n"
	             "float Split = 2.0 * frac(Seed * 7.31) - 1.0;\n"
	             "float2 Jet = Outward * (33.0 + 9.0 * Seed) + Across * (Split * 7.0);\n"
	             "float2 AtLip = Across * (0.40 * Split) - Outward * 1.80;\n"
	             "float3 Offset = float3(AtLip + Jet * T, 3.25 - 43.0*T - 490.0*T*T);\n"
	             "OutPosition = Mouth + Offset;\n"
	             "OutVelocity = float3(Jet, -43.0 - 980.0*T);\n"
	             "OutAlive = Alive && (Count > 0) && all(abs(Offset.xy) <= HalfBox.xy) && Offset.z > -106.0;\n"
	             "float Fade = lerp(1.0, 0.5, smoothstep(0.10, 0.34, T))*(1.0 - smoothstep(0.405, 0.425, T));\n"
	             "float Catch = 1.0 - smoothstep(0.0, 0.055, abs(T - 0.04 - 0.33*Seed));\n"
	             "OutColor = float4(float3(0.024, 0.032, 0.039) * (0.72 + 0.68*Catch), Fade*(0.66 + 0.34*Seed));\n"
	             "OutSize = float2(18.0 - 18.0*T, 10.0 + 34.0*T);\n");
	const FName ModuleName(bSpawn ? TEXT("BankRunoffSpawn") : TEXT("BankRunoffFall"));
	return CreateScratchPadHlslModule(System, ModuleName, Code, Inputs, Outputs);
}

/** Outdoor weather dies under roofs. Shuangjin's local effects stay inside their sources. */
void CreatePostModules(EMurimWeatherVfxKind Kind, int32 MaxParticles, FEmitterBuild& Build)
{
	if (IsOutdoorWeatherKind(Kind))
	{
		Build.SpawnPostModule = CreateShelterGridKillModule(Build.System, /*bIsSpawnStage=*/true);
		Build.UpdatePostModule = CreateShelterGridKillModule(Build.System, /*bIsSpawnStage=*/false);
	}
	else if (IsShuangjinLocalKind(Kind))
	{
		const FVector3f BoxHalf = MakeWeatherRecipe(Kind, MaxParticles, false).BoxSize * 0.5f;
		Build.SpawnPostModule = CreateSourceContainmentModule(Build.System, /*bIsSpawnStage=*/true, BoxHalf);
		Build.UpdatePostModule = CreateSourceContainmentModule(Build.System, /*bIsSpawnStage=*/false, BoxHalf);
	}
}

void BuildWeatherEmitters(const FEmitterBuild& Build, EMurimWeatherVfxKind Kind, int32 MaxParticles,
                          UMaterialInterface* PrimaryMaterial, UMaterialInterface* SecondaryMaterial)
{
	if (Kind == EMurimWeatherVfxKind::WindGustStreaks)
	{
		BuildWindGustRibbonSystem(Build, PrimaryMaterial, MaxParticles);
		return;
	}
	const bool bRain = Kind == EMurimWeatherVfxKind::RainWithRipples || Kind == EMurimWeatherVfxKind::RainOnly;
	const int32 PrimaryCap = bRain ? FMath::Max(8, (MaxParticles * 17) / 25) : MaxParticles;
	BuildEmitterFromRecipe(Build, MakeWeatherRecipe(Kind, PrimaryCap, false), PrimaryMaterial);
	if (Kind == EMurimWeatherVfxKind::RainWithRipples)
	{
		const int32 RippleCap = FMath::Max(8, MaxParticles - PrimaryCap);
		BuildEmitterFromRecipe(Build, MakeWeatherRecipe(Kind, RippleCap, true),
		                       SecondaryMaterial ? SecondaryMaterial : PrimaryMaterial);
	}
}

/** Bakes the ordered outlets into the system's source arrays. */
bool PlaceBankRunoffOutlets(UNiagaraSystem* System, const TArray<FVector>& OutletsCm)
{
	auto* Positions =
	    FindArrayUserParameter<UNiagaraDataInterfaceArrayPosition>(System, MurimNiagaraParams::SourceLocations);
	auto* Extents = FindArrayUserParameter<UNiagaraDataInterfaceArrayFloat3>(System, MurimNiagaraParams::SourceExtents);
	if (!Positions || !Extents)
	{
		return false;
	}
	Extents->FloatData.Init(FVector(30.0), OutletsCm.Num());
	Extents->InternalFloatData.Init(FVector3f(30.0f), OutletsCm.Num());
	for (const FVector& P : OutletsCm)
	{
		Positions->PositionData.Emplace(static_cast<float>(P.X), static_cast<float>(P.Y), static_cast<float>(P.Z));
	}
	return true;
}

FEmitterRecipe MakeBankRunoffRecipe()
{
	FEmitterRecipe R;
	R.EmitterName = TEXT("SJ_BankRunoff");
	R.MaxParticles = 112;
	R.SpawnRate = 180.0f; // 36 / s per outlet at full flow, at most 77 live in steady state.
	R.LifetimeMin = R.LifetimeMax = 0.425f;
	R.SpriteSize = FVector2f(18.0f, 10.0f);
	R.BoxSize = FVector3f::ZeroVector;
	R.BaseVelocity = FVector3f::ZeroVector;
	R.WindScale = 0.0f;
	R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
	return R;
}

void CompileAndMarkDirty(UNiagaraSystem* System)
{
	System->RequestCompile(true);
	System->WaitForCompilationComplete(false, false);
	System->MarkPackageDirty();
}

struct FWeatherNiagaraBuildRequest
{
	FString PackagePath;
	FString SystemKind;
	UMaterialInterface* PrimaryMaterial = nullptr;
	UMaterialInterface* SecondaryMaterial = nullptr;
	int32 MaxParticles = 128;
};

UNiagaraSystem* ConstructWeatherNiagaraSystemUncompiled(const FWeatherNiagaraBuildRequest& Req, FString& OutPkgName)
{
	const EMurimWeatherVfxKind Kind = ParseVfxKind(Req.SystemKind);
	if (Kind == EMurimWeatherVfxKind::Invalid)
	{
		UE_LOG(LogMurimVfxBuilder, Error, TEXT("Unsupported SystemKind '%s'."), *Req.SystemKind);
		return nullptr;
	}
	if (IsShuangjinLocalKind(Kind) && (!Req.PrimaryMaterial || Req.MaxParticles <= 0))
	{
		UE_LOG(LogMurimVfxBuilder, Error,
		       TEXT("SJ local SystemKind '%s' requires a valid PrimaryMaterial and positive MaxParticles."),
		       *Req.SystemKind);
		return nullptr;
	}

	UNiagaraSystem* System = CreateFreshSystemPackage(Req.PackagePath, OutPkgName);
	UNiagaraEmitter* MinimalTemplate = LoadMinimalTemplateEmitter();
	if (!System || !MinimalTemplate)
	{
		UE_LOG(LogMurimVfxBuilder, Warning,
		       TEXT("BuildWeatherNiagaraSystem aborted (System=%d, MinimalTemplate=%d, Path=%s)."),
		       System != nullptr ? 1 : 0, MinimalTemplate != nullptr ? 1 : 0, *Req.PackagePath);
		return nullptr;
	}

	const int32 ClampedMax = FMath::Clamp(Req.MaxParticles, 16, 12000);
	{
		TUniquePtr<FNiagaraExternalEditContext> ContextPtr = MakeUnique<FNiagaraExternalEditContext>(System);
		RegisterMurimUserParameters(System, *ContextPtr);
		FEmitterBuild Build{System, MinimalTemplate, ContextPtr};
		CreatePostModules(Kind, ClampedMax, Build);
		BuildWeatherEmitters(Build, Kind, ClampedMax, Req.PrimaryMaterial, Req.SecondaryMaterial);

		for (const FText& Err : ContextPtr->Errors)
		{
			UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Niagara edit context issue on '%s': %s"), *OutPkgName,
			       *Err.ToString());
		}
	}
	return System;
}
} // namespace

UNiagaraSystem* UMurimVfxBuilderLibrary::BuildWeatherNiagaraSystem(const FString& PackagePath,
                                                                   const FString& SystemKind,
                                                                   UMaterialInterface* PrimaryMaterial,
                                                                   UMaterialInterface* SecondaryMaterial,
                                                                   int32 MaxParticles)
{
	FString PkgName;
	const FWeatherNiagaraBuildRequest Req{PackagePath, SystemKind, PrimaryMaterial, SecondaryMaterial, MaxParticles};
	UNiagaraSystem* System = ConstructWeatherNiagaraSystemUncompiled(Req, PkgName);
	if (!System)
	{
		return nullptr;
	}

	CompileAndMarkDirty(System);
	if (GEditor && PkgName.StartsWith(TEXT("/Game/")))
	{
		UEditorLoadingAndSavingUtils::SavePackages({System->GetOutermost()}, /*bOnlyDirty=*/false);
	}
	return System;
}

TArray<UNiagaraSystem*> UMurimVfxBuilderLibrary::BuildWeatherNiagaraSystemsBatch(
    const TArray<FString>& PackagePaths, const TArray<FString>& SystemKinds, UMaterialInterface* PrimaryMaterial,
    UMaterialInterface* SecondaryMaterial, const TArray<int32>& MaxParticlesList)
{
	TArray<UNiagaraSystem*> Systems;
	if (PackagePaths.Num() != SystemKinds.Num() || PackagePaths.Num() != MaxParticlesList.Num())
	{
		UE_LOG(LogMurimVfxBuilder, Warning,
		       TEXT("BuildWeatherNiagaraSystemsBatch aborted: mismatched array lengths (%d, %d, %d)."),
		       PackagePaths.Num(), SystemKinds.Num(), MaxParticlesList.Num());
		return Systems;
	}

	const int32 Count = PackagePaths.Num();
	Systems.SetNumZeroed(Count);
	TArray<TStrongObjectPtr<UNiagaraSystem>> PinnedSystems;
	PinnedSystems.SetNum(Count);
	TArray<FString> PkgNames;
	PkgNames.SetNum(Count);

	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		const FWeatherNiagaraBuildRequest Req{PackagePaths[Idx], SystemKinds[Idx], PrimaryMaterial, SecondaryMaterial,
		                                      MaxParticlesList[Idx]};
		UNiagaraSystem* System = ConstructWeatherNiagaraSystemUncompiled(Req, PkgNames[Idx]);
		if (System)
		{
			const bool bForceCompile = PkgNames[Idx].StartsWith(TEXT("/Game/"));
			System->RequestCompile(bForceCompile);
			PinnedSystems[Idx] = TStrongObjectPtr<UNiagaraSystem>(System);
			Systems[Idx] = System;
		}
	}

	TArray<UPackage*> PackagesToSave;
	for (int32 Idx = 0; Idx < Count; ++Idx)
	{
		if (UNiagaraSystem* System = PinnedSystems[Idx].Get())
		{
			System->WaitForCompilationComplete(false, false);
			System->MarkPackageDirty();
			if (GEditor && PkgNames[Idx].StartsWith(TEXT("/Game/")))
			{
				PackagesToSave.Add(System->GetOutermost());
			}
		}
	}
	if (GEditor && !PackagesToSave.IsEmpty())
	{
		UEditorLoadingAndSavingUtils::SavePackages(PackagesToSave, /*bOnlyDirty=*/false);
	}
	return Systems;
}

UNiagaraSystem* UMurimVfxBuilderLibrary::BuildCrossingsBankRunoff(UMaterialInterface* Material,
                                                                 const TArray<FVector>& OutletsCm)
{
	UNiagaraEmitter* Template = LoadMinimalTemplateEmitter();
	if (!Template || !Material || OutletsCm.Num() != 5)
	{
		return nullptr;
	}
	FString Package;
	UNiagaraSystem* System = CreateFreshSystemPackage(MurimAssetPaths::CrossingsBankRunoff, Package);
	if (!System)
	{
		return nullptr;
	}
	{
		auto Context = MakeUnique<FNiagaraExternalEditContext>(System);
		RegisterMurimUserParameters(System, *Context);
		UNiagaraScript* Spawn = CreateBankRunoffModule(System, true);
		UNiagaraScript* Fall = CreateBankRunoffModule(System, false);
		if (!Spawn || !Fall || !PlaceBankRunoffOutlets(System, OutletsCm))
		{
			return nullptr;
		}
		BuildEmitterFromRecipe({System, Template, Context, Spawn, Fall}, MakeBankRunoffRecipe(), Material);
		for (const FText& Error : Context->Errors)
		{
			UE_LOG(LogMurimVfxBuilder, Error, TEXT("Bank runoff: %s"), *Error.ToString());
		}
		if (!Context->Errors.IsEmpty())
		{
			return nullptr;
		}
	}
	CompileAndMarkDirty(System);
	return System->IsValid() ? System : nullptr; // Python validates and saves this package.
}
