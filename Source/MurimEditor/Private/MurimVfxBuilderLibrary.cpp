#include "MurimVfxBuilderLibrary.h"

#include "AssetRegistry/AssetRegistryModule.h"
#include "Core/MurimConstants.h"
#include "Editor.h"
#include "FileHelpers.h"
#include "Misc/PackageName.h"
#include "NiagaraEditorSettings.h"
#include "NiagaraEmitter.h"
#include "NiagaraEmitterHandle.h"
#include "NiagaraExternalSystemEditorUtilities.h"
#include "NiagaraScript.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraSystem.h"
#include "NiagaraSystemFactoryNew.h"
#include "NiagaraTypes.h"
#include "UObject/Package.h"

DEFINE_LOG_CATEGORY_STATIC(LogMurimVfxBuilder, Log, All);

namespace
{
	enum class EMurimWeatherVfxKind : uint8
	{
		Invalid = 0,
		Mist,
		RainWithRipples,
		Snow,
		AutumnLeaves2x2SubUV,
		BlossomPetals2x2SubUV,
		SunlitMotes,
		Fireflies,
		WindGustStreaks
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
		float CurlStrength = 0.0f;
		float CurlFrequency = 0.5f;
		FLinearColor BaseColor = FLinearColor::White;
		ENiagaraSpriteAlignment Alignment = ENiagaraSpriteAlignment::Unaligned;
		ENiagaraSpriteFacingMode FacingMode = ENiagaraSpriteFacingMode::FaceCamera;
		FVector2D SubImageSize = FVector2D(1.0, 1.0);
		bool bHorizontalFlat = false;
		bool bEnableSubUV = false;
		bool bExpandSize = false;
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
			{TEXT("Snow"), EMurimWeatherVfxKind::Snow},
			{TEXT("AutumnLeaves2x2SubUV"), EMurimWeatherVfxKind::AutumnLeaves2x2SubUV},
			{TEXT("BlossomPetals2x2SubUV"), EMurimWeatherVfxKind::BlossomPetals2x2SubUV},
			{TEXT("SunlitMotes"), EMurimWeatherVfxKind::SunlitMotes},
			{TEXT("Fireflies"), EMurimWeatherVfxKind::Fireflies},
			{TEXT("WindGustStreaks"), EMurimWeatherVfxKind::WindGustStreaks},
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
		OutPkgName = FPackageName::ObjectPathToPackageName(PackagePath);
		if (!FPackageName::IsValidLongPackageName(OutPkgName))
		{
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

	void RegisterMurimUserParameters(UNiagaraSystem* System, FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_UserVariable SpawnScaleVar;
		SpawnScaleVar.Name = MurimNiagaraParams::SpawnRateScale;
		SpawnScaleVar.Type = FNiagaraTypeDefinition::GetFloatDef();
		SpawnScaleVar.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(1.0f));
		UNiagaraExternalEditUtilities::AddUserVariable(System, SpawnScaleVar, Context);

		FNiagaraExt_UserVariable SimSpeedVar;
		SimSpeedVar.Name = MurimNiagaraParams::SimulationSpeed;
		SimSpeedVar.Type = FNiagaraTypeDefinition::GetFloatDef();
		SimSpeedVar.DefaultValue.InitializeAs<FNiagaraFloat>(FNiagaraFloat(1.0f));
		UNiagaraExternalEditUtilities::AddUserVariable(System, SimSpeedVar, Context);

		FNiagaraExt_UserVariable WindVar;
		WindVar.Name = MurimNiagaraParams::WindVector;
		WindVar.Type = FNiagaraTypeDefinition::GetVec3Def();
		const FVector3f DefaultWind(0.25f, 0.14f, 0.0f);
		WindVar.DefaultValue.InitializeAs(FNiagaraTypeDefinition::GetVec3Struct(), reinterpret_cast<const uint8*>(&DefaultWind));
		UNiagaraExternalEditUtilities::AddUserVariable(System, WindVar, Context);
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
		return LoadObject<UNiagaraEmitter>(nullptr, TEXT("/Niagara/DefaultAssets/Templates/Emitters/Minimal.Minimal"));
	}

	struct FModuleLookupSpec
	{
		FName EmitterName;
		FName ScriptName;
		const TCHAR* ScriptAssetPath = nullptr;
		const TCHAR* Prefix = nullptr;
	};

	FName EnsureModuleInStack(
		UNiagaraSystem* System,
		const FModuleLookupSpec& Spec,
		FNiagaraExternalEditContext& Context,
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

	bool FindEditableInputName(
		const FNiagaraExt_ModuleTopology& ModTopo,
		std::initializer_list<const TCHAR*> Candidates,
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
	void SetTypedInput(
		const FNiagaraExt_StackItemReference& ModRef,
		const FNiagaraExt_ModuleTopology& ModTopo,
		std::initializer_list<const TCHAR*> Candidates,
		const TVal& Value,
		FNiagaraExternalEditContext& Context)
	{
		FName InputName;
		if (!FindEditableInputName(ModTopo, Candidates, InputName))
		{
			UE_LOG(
				LogMurimVfxBuilder,
				Warning,
				TEXT("Editable input not found on %s::%s (first candidate '%s')."),
				*ModRef.EmitterName.ToString(),
				*ModRef.ModuleName.ToString(),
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
			if (DisplayStr.Equals(DesiredValue, ESearchCase::IgnoreCase) || InternalStr.Equals(DesiredValue, ESearchCase::IgnoreCase))
			{
				return Idx;
			}
		}
		for (int32 Idx = 0; Idx < Count; ++Idx)
		{
			const FString DisplayStr = Enum->GetDisplayNameTextByIndex(Idx).ToString();
			const FString InternalStr = Enum->GetNameStringByIndex(Idx);
			if (DisplayStr.Contains(DesiredValue, ESearchCase::IgnoreCase) || InternalStr.Contains(DesiredValue, ESearchCase::IgnoreCase))
			{
				return Idx;
			}
		}
		return INDEX_NONE;
	}

	void SetInputEnumByName(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		const FString& DesiredValue,
		FNiagaraExternalEditContext& Context)
	{
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);
		FNiagaraExt_StackInputValue CurVal;
		UNiagaraExternalEditUtilities::GetStackInputData(InputRef, CurVal, Context);
		const FNiagaraExt_StackInputData_Enum* EnumData = CurVal.GetPtr<FNiagaraExt_StackInputData_Enum>();
		if (!EnumData || !EnumData->Enum)
		{
			UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Enum input '%s' missing on %s::%s."), *InputName.ToString(), *ModRef.EmitterName.ToString(), *ModRef.ModuleName.ToString());
			return;
		}
		const int32 MatchIdx = FindMatchingEnumIndex(EnumData->Enum, DesiredValue);
		if (MatchIdx == INDEX_NONE)
		{
			UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Enum value '%s' not found on '%s' (%s::%s)."), *DesiredValue, *InputName.ToString(), *ModRef.EmitterName.ToString(), *ModRef.ModuleName.ToString());
			return;
		}
		FNiagaraExt_StackInputValue NewVal;
		FNiagaraExt_StackInputData_Enum& NewEnum = NewVal.InitializeAs<FNiagaraExt_StackInputData_Enum>();
		NewEnum.Enum = EnumData->Enum;
		NewEnum.EnumName = EnumData->Enum->GetNameByValue(EnumData->Enum->GetValueByIndex(MatchIdx));
		NewEnum.DisplayName = EnumData->Enum->GetDisplayNameTextByIndex(MatchIdx);
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, NewVal, Context);
	}

	void RebuildEditContextAfterSwitch(
		UNiagaraSystem* System,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr,
		FNiagaraExt_StackItemReference& ModRef,
		FNiagaraExt_ModuleTopology& OutTopo)
	{
		ContextPtr.Reset();
		ContextPtr = MakeUnique<FNiagaraExternalEditContext>(System);
		ModRef = FNiagaraExt_StackItemReference(System, ModRef.EmitterName, ModRef.ScriptName, ModRef.ModuleName);
		UNiagaraExternalEditUtilities::GetModuleTopology(ModRef, OutTopo, *ContextPtr);
	}

	void BindFloatMultiplyUserParam(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		float BaseScalar,
		FName UserParamName,
		FNiagaraExternalEditContext& Context)
	{
		UNiagaraScript* MulFloat = LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_Float.Multiply_Float"));
		if (!MulFloat)
		{
			return;
		}
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);

		FNiagaraExt_StackInputValue DynVal;
		DynVal.InitializeAs<FNiagaraExt_StackInputData_DynamicInput>().DynamicInputAsset = MulFloat;
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, DynVal, Context);

		FNiagaraExt_DynamicInputChainRef Chain;
		UNiagaraExternalEditUtilities::GetDynamicInputChain(InputRef, Chain, Context);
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

	void BindVec3MultiplyUserParam(
		const FNiagaraExt_StackItemReference& ModRef,
		FName InputName,
		float WindScale,
		FName UserParamName,
		FNiagaraExternalEditContext& Context)
	{
		UNiagaraScript* MulVec = LoadObject<UNiagaraScript>(nullptr, TEXT("/Niagara/DynamicInputs/Multiply/Multiply_VectorByFloat.Multiply_VectorByFloat"));
		if (!MulVec)
		{
			return;
		}
		FNiagaraExt_StackItemReference InputRef = ModRef;
		InputRef.InputNameStack.Add(InputName);

		FNiagaraExt_StackInputValue DynVal;
		DynVal.InitializeAs<FNiagaraExt_StackInputData_DynamicInput>().DynamicInputAsset = MulVec;
		UNiagaraExternalEditUtilities::SetStackInputData(InputRef, DynVal, Context);

		FNiagaraExt_DynamicInputChainRef Chain;
		UNiagaraExternalEditUtilities::GetDynamicInputChain(InputRef, Chain, Context);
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

	void ConfigureEmitterPropertiesAndRenderer(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		UMaterialInterface* Material)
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
			Data->SimTarget = ENiagaraSimTarget::CPUSim;
			Data->bLocalSpace = false;
			Data->bDeterminism = true;
			Data->RandomSeed = 20260101;
			Data->CalculateBoundsMode = ENiagaraEmitterCalculateBoundMode::Fixed;
			Data->FixedBounds = FBox(FVector(-6000.0, -6000.0, -4000.0), FVector(6000.0, 6000.0, 4000.0));
			Data->AllocationMode = EParticleAllocationMode::FixedCount;
			Data->PreAllocationCount = FMath::Max(1, Recipe.MaxParticles);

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
			return;
		}
	}

	void ConfigureInitializeParticle(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
	{
		FNiagaraExt_ModuleTopology InitTopo;
		const FName InitMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Initialization/InitializeParticle.InitializeParticle"), TEXT("InitializeParticle")},
			*ContextPtr, InitTopo);
		if (InitMod.IsNone())
		{
			return;
		}
		FNiagaraExt_StackItemReference InitRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), InitMod);
		const bool bRandomLifetime = Recipe.LifetimeMax > Recipe.LifetimeMin;
		SetInputEnumByName(InitRef, TEXT("Lifetime Mode"), bRandomLifetime ? TEXT("Random") : TEXT("Direct Set"), *ContextPtr);
		SetInputEnumByName(InitRef, TEXT("Color Mode"), TEXT("Direct Set"), *ContextPtr);
		SetInputEnumByName(InitRef, TEXT("Sprite Size Mode"), TEXT("Non-Uniform"), *ContextPtr);
		RebuildEditContextAfterSwitch(System, ContextPtr, InitRef, InitTopo);

		if (bRandomLifetime)
		{
			SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime Min")}, FNiagaraFloat(Recipe.LifetimeMin), *ContextPtr);
			SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime Max")}, FNiagaraFloat(Recipe.LifetimeMax), *ContextPtr);
		}
		else
		{
			SetTypedInput<FNiagaraFloat>(InitRef, InitTopo, {TEXT("Lifetime")}, FNiagaraFloat(Recipe.LifetimeMin), *ContextPtr);
		}
		SetTypedInput<FLinearColor>(InitRef, InitTopo, {TEXT("Color")}, Recipe.BaseColor, *ContextPtr);
		SetTypedInput<FVector2f>(InitRef, InitTopo, {TEXT("Sprite Size")}, Recipe.SpriteSize, *ContextPtr);
	}

	void ConfigureSpawnModules(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
	{
		FNiagaraExt_ModuleTopology SpawnRateTopo;
		const FName SpawnRateMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("EmitterUpdateScript"), TEXT("/Niagara/Modules/Emitter/SpawnRate.SpawnRate"), TEXT("SpawnRate")},
			*ContextPtr, SpawnRateTopo);
		if (!SpawnRateMod.IsNone())
		{
			FNiagaraExt_StackItemReference ModRef(System, Recipe.EmitterName, TEXT("EmitterUpdateScript"), SpawnRateMod);
			FName SpawnInput;
			if (FindEditableInputName(SpawnRateTopo, {TEXT("SpawnRate")}, SpawnInput))
			{
				BindFloatMultiplyUserParam(ModRef, SpawnInput, Recipe.SpawnRate, MurimNiagaraParams::SpawnRateScale, *ContextPtr);
			}
		}

		ConfigureInitializeParticle(System, Recipe, ContextPtr);

		FNiagaraExt_ModuleTopology BoxTopo;
		const FName BoxMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Location/BoxLocation.BoxLocation"), TEXT("BoxLocation")},
			*ContextPtr, BoxTopo);
		if (!BoxMod.IsNone())
		{
			FNiagaraExt_StackItemReference BoxRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), BoxMod);
			SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Size")}, Recipe.BoxSize, *ContextPtr);
			SetTypedInput<FVector3f>(BoxRef, BoxTopo, {TEXT("Box Offset"), TEXT("Offset")}, Recipe.BoxOffset, *ContextPtr);
		}

		FNiagaraExt_ModuleTopology VelTopo;
		const FName VelMod = EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleSpawnScript"), TEXT("/Niagara/Modules/Spawn/Velocity/AddVelocity.AddVelocity"), TEXT("AddVelocity")},
			*ContextPtr, VelTopo);
		if (!VelMod.IsNone())
		{
			FNiagaraExt_StackItemReference VelRef(System, Recipe.EmitterName, TEXT("ParticleSpawnScript"), VelMod);
			SetTypedInput<FVector3f>(VelRef, VelTopo, {TEXT("Velocity")}, Recipe.BaseVelocity, *ContextPtr);
		}
	}

	void ConfigureUpdateForces(UNiagaraSystem* System, const FEmitterRecipe& Recipe, FNiagaraExternalEditContext& Context)
	{
		if (Recipe.WindScale > 0.0f)
		{
			FNiagaraExt_ModuleTopology WindTopo;
			const FName WindMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Forces/WindForce.WindForce"), TEXT("WindForce")},
				Context, WindTopo);
			FName WindInput;
			if (!WindMod.IsNone() && FindEditableInputName(WindTopo, {TEXT("Wind Velocity"), TEXT("Wind Speed"), TEXT("Wind")}, WindInput))
			{
				FNiagaraExt_StackItemReference WindRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), WindMod);
				BindVec3MultiplyUserParam(WindRef, WindInput, Recipe.WindScale, MurimNiagaraParams::WindVector, Context);
			}
		}

		if (Recipe.CurlStrength > 0.0f)
		{
			FNiagaraExt_ModuleTopology CurlTopo;
			const FName CurlMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Forces/CurlNoiseForce.CurlNoiseForce"), TEXT("CurlNoiseForce")},
				Context, CurlTopo);
			if (!CurlMod.IsNone())
			{
				FNiagaraExt_StackItemReference CurlRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), CurlMod);
				SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Strength")}, FNiagaraFloat(Recipe.CurlStrength), Context);
				SetTypedInput<FNiagaraFloat>(CurlRef, CurlTopo, {TEXT("Noise Frequency")}, FNiagaraFloat(Recipe.CurlFrequency), Context);
			}
		}

		// Integrate AddVelocity, WindForce, and CurlNoiseForce into particle Position every update.
		FNiagaraExt_ModuleTopology SolveTopo;
		EnsureModuleInStack(
			System,
			{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Solvers/SolveForcesAndVelocity.SolveForcesAndVelocity"), TEXT("SolveForcesAndVelocity")},
			Context, SolveTopo);
	}

	void ConfigureUpdateAppearance(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
	{
		if (Recipe.bExpandSize)
		{
			FNiagaraExt_ModuleTopology ScaleTopo;
			const FName ScaleMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Size/ScaleSpriteSize.ScaleSpriteSize"), TEXT("ScaleSpriteSize")},
				*ContextPtr, ScaleTopo);
			if (!ScaleMod.IsNone())
			{
				FNiagaraExt_StackItemReference ScaleRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), ScaleMod);
				SetInputEnumByName(ScaleRef, TEXT("Scale Sprite Size Mode"), TEXT("Uniform Curve"), *ContextPtr);
				RebuildEditContextAfterSwitch(System, ContextPtr, ScaleRef, ScaleTopo);
				SetTypedInput<FNiagaraFloat>(ScaleRef, ScaleTopo, {TEXT("Uniform Curve Scale")}, FNiagaraFloat(2.4f), *ContextPtr);
			}
		}

		if (Recipe.bEnableSubUV)
		{
			FNiagaraExt_ModuleTopology SubUvTopo;
			const FName SubUvMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/SubUV/SubUVAnimation.SubUVAnimation"), TEXT("SubUVAnimation")},
				*ContextPtr, SubUvTopo);
			if (!SubUvMod.IsNone())
			{
				FNiagaraExt_StackItemReference SubUvRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), SubUvMod);
				const float NumFrames = static_cast<float>(FMath::Max(1.0, Recipe.SubImageSize.X * Recipe.SubImageSize.Y));
				SetTypedInput<FNiagaraFloat>(SubUvRef, SubUvTopo, {TEXT("Number Of Frames")}, FNiagaraFloat(NumFrames), *ContextPtr);
				SetTypedInput<FNiagaraFloat>(SubUvRef, SubUvTopo, {TEXT("SubUV Lookup Index"), TEXT("Start Frame"), TEXT("Sub Image Index")}, FNiagaraFloat(0.0f), *ContextPtr);
			}
		}

		if (Recipe.bHorizontalFlat)
		{
			FNiagaraExt_ModuleTopology FaceTopo;
			const FName FaceMod = EnsureModuleInStack(
				System,
				{Recipe.EmitterName, TEXT("ParticleUpdateScript"), TEXT("/Niagara/Modules/Update/Renderers/Sprite/SpriteFacingAndAlignment.SpriteFacingAndAlignment"), TEXT("SpriteFacingAndAlignment")},
				*ContextPtr, FaceTopo);
			if (!FaceMod.IsNone())
			{
				FNiagaraExt_StackItemReference FaceRef(System, Recipe.EmitterName, TEXT("ParticleUpdateScript"), FaceMod);
				SetTypedInput<FNiagaraBool>(FaceRef, FaceTopo, {TEXT("WriteFacing")}, FNiagaraBool(true), *ContextPtr);
				SetTypedInput<FNiagaraBool>(FaceRef, FaceTopo, {TEXT("WriteAlignment")}, FNiagaraBool(true), *ContextPtr);
				RebuildEditContextAfterSwitch(System, ContextPtr, FaceRef, FaceTopo);
				SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Facing")}, FVector3f(0.0f, 0.0f, 1.0f), *ContextPtr);
				SetTypedInput<FVector3f>(FaceRef, FaceTopo, {TEXT("Sprite Alignment")}, FVector3f(1.0f, 0.0f, 0.0f), *ContextPtr);
			}
		}
	}

	void ConfigureUpdateModules(
		UNiagaraSystem* System,
		const FEmitterRecipe& Recipe,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
	{
		ConfigureUpdateForces(System, Recipe, *ContextPtr);
		ConfigureUpdateAppearance(System, Recipe, ContextPtr);
	}

	void BuildEmitterFromRecipe(
		UNiagaraSystem* System,
		UNiagaraEmitter* TemplateEmitter,
		const FEmitterRecipe& Recipe,
		UMaterialInterface* Material,
		TUniquePtr<FNiagaraExternalEditContext>& ContextPtr)
	{
		FNiagaraExt_EmitterTopology EmitterTopo;
		UNiagaraExternalEditUtilities::AddEmitter(TemplateEmitter, Recipe.EmitterName, EmitterTopo, *ContextPtr);
		ConfigureSpawnModules(System, Recipe, ContextPtr);
		ConfigureUpdateModules(System, Recipe, ContextPtr);
		ConfigureEmitterPropertiesAndRenderer(System, Recipe, Material);
	}

	FEmitterRecipe MakeMistRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("ValleyMist");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 14.0f;
		R.LifetimeMax = 20.0f;
		R.SpawnRate = FMath::Min(30.0f, static_cast<float>(MaxParticles) / 15.0f);
		R.SpriteSize = FVector2f(1650.0f, 720.0f);
		R.BoxSize = FVector3f(8600.0f, 8600.0f, 680.0f);
		R.BaseVelocity = FVector3f(14.0f, 8.0f, 2.5f);
		R.WindScale = 95.0f;
		R.CurlStrength = 24.0f;
		R.CurlFrequency = 0.06f;
		R.BaseColor = FLinearColor(0.88f, 0.92f, 0.97f, 0.068f);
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
			R.LifetimeMax = 1.22f;
			R.SpawnRate = FMath::Min(2400.0f, static_cast<float>(MaxParticles) / 1.50f);
			R.SpriteSize = FVector2f(11.0f, 240.0f);
			R.BoxSize = FVector3f(4200.0f, 4200.0f, 1600.0f);
			R.BoxOffset = FVector3f(0.0f, 0.0f, -900.0f);
			R.BaseVelocity = FVector3f(0.0f, 0.0f, -2050.0f);
			R.WindScale = 480.0f;
			R.BaseColor = FLinearColor(0.86f, 0.91f, 0.97f, 0.56f);
			R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
			return R;
		}
		R.EmitterName = TEXT("SplashRipples");
		R.LifetimeMin = 0.26f;
		R.LifetimeMax = 0.62f;
		R.SpawnRate = FMath::Min(1100.0f, static_cast<float>(MaxParticles) / 0.80f);
		R.SpriteSize = FVector2f(19.0f, 19.0f);
		R.BoxSize = FVector3f(3800.0f, 3800.0f, 120.0f);
		R.BoxOffset = FVector3f(0.0f, 0.0f, -2360.0f);
		R.BaseVelocity = FVector3f::ZeroVector;
		R.BaseColor = FLinearColor(0.88f, 0.93f, 0.98f, 0.36f);
		R.Alignment = ENiagaraSpriteAlignment::CustomAlignment;
		R.FacingMode = ENiagaraSpriteFacingMode::CustomFacingVector;
		R.bHorizontalFlat = true;
		R.bExpandSize = true;
		return R;
	}

	FEmitterRecipe MakeSnowRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("Snowflakes");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 5.5f;
		R.LifetimeMax = 8.0f;
		R.SpawnRate = FMath::Min(540.0f, static_cast<float>(MaxParticles) / 6.8f);
		R.SpriteSize = FVector2f(17.5f, 17.5f);
		R.BoxSize = FVector3f(4600.0f, 4600.0f, 2100.0f);
		R.BoxOffset = FVector3f(0.0f, 0.0f, -720.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, -190.0f);
		R.WindScale = 230.0f;
		R.CurlStrength = 70.0f;
		R.CurlFrequency = 0.35f;
		R.BaseColor = FLinearColor(0.96f, 0.98f, 1.00f, 0.80f);
		return R;
	}

	FEmitterRecipe MakeLeavesRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("AutumnLeaves");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 5.5f;
		R.LifetimeMax = 7.5f;
		R.SpawnRate = FMath::Min(175.0f, static_cast<float>(MaxParticles) / 6.5f);
		R.SpriteSize = FVector2f(28.0f, 28.0f);
		R.BoxSize = FVector3f(4200.0f, 4200.0f, 1800.0f);
		R.BoxOffset = FVector3f(0.0f, 0.0f, -600.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, -135.0f);
		R.WindScale = 290.0f;
		R.CurlStrength = 98.0f;
		R.CurlFrequency = 0.45f;
		R.BaseColor = FLinearColor(1.0f, 0.74f, 0.38f, 0.96f);
		R.SubImageSize = FVector2D(2.0, 2.0);
		R.bEnableSubUV = true;
		return R;
	}

	FEmitterRecipe MakeBlossomPetalsRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("BlossomPetals");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 6.0f;
		R.LifetimeMax = 9.0f;
		R.SpawnRate = FMath::Min(120.0f, static_cast<float>(MaxParticles) / 7.5f);
		R.SpriteSize = FVector2f(22.0f, 22.0f);
		R.BoxSize = FVector3f(3800.0f, 3800.0f, 1100.0f);
		R.BaseVelocity = FVector3f(24.0f, 16.0f, -58.0f);
		R.WindScale = 240.0f;
		R.CurlStrength = 88.0f;
		R.CurlFrequency = 0.34f;
		R.BaseColor = FLinearColor(1.00f, 0.82f, 0.86f, 0.94f);
		R.SubImageSize = FVector2D(2.0, 2.0);
		R.bEnableSubUV = true;
		return R;
	}

	FEmitterRecipe MakeSunlitMotesRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("SunlitMotes");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 6.0f;
		R.LifetimeMax = 9.5f;
		R.SpawnRate = FMath::Min(70.0f, static_cast<float>(MaxParticles) / 8.0f);
		R.SpriteSize = FVector2f(9.5f, 9.5f);
		R.BoxSize = FVector3f(2800.0f, 2800.0f, 520.0f);
		R.BaseVelocity = FVector3f(5.0f, 3.0f, 8.0f);
		R.WindScale = 52.0f;
		R.CurlStrength = 42.0f;
		R.CurlFrequency = 0.24f;
		R.BaseColor = FLinearColor(1.00f, 0.94f, 0.76f, 0.42f);
		return R;
	}

	FEmitterRecipe MakeFirefliesRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("Fireflies");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 4.5f;
		R.LifetimeMax = 6.8f;
		R.SpawnRate = FMath::Min(72.0f, static_cast<float>(MaxParticles) / 5.6f);
		R.SpriteSize = FVector2f(17.0f, 17.0f);
		R.BoxSize = FVector3f(2000.0f, 3200.0f, 180.0f);
		R.BaseVelocity = FVector3f(0.0f, 0.0f, 8.0f);
		R.WindScale = 28.0f;
		R.CurlStrength = 62.0f;
		R.CurlFrequency = 0.50f;
		R.BaseColor = FLinearColor(1.00f, 0.82f, 0.32f, 0.96f);
		return R;
	}

	FEmitterRecipe MakeWindGustStreaksRecipe(int32 MaxParticles)
	{
		FEmitterRecipe R;
		R.EmitterName = TEXT("WindGustStreaks");
		R.MaxParticles = MaxParticles;
		R.LifetimeMin = 2.4f;
		R.LifetimeMax = 4.0f;
		R.SpawnRate = FMath::Min(55.0f, static_cast<float>(MaxParticles) / 3.2f);
		R.SpriteSize = FVector2f(26.0f, 460.0f);
		R.BoxSize = FVector3f(5800.0f, 5800.0f, 420.0f);
		R.BaseVelocity = FVector3f(140.0f, 80.0f, 6.0f);
		R.WindScale = 680.0f;
		R.CurlStrength = 55.0f;
		R.CurlFrequency = 0.14f;
		R.BaseColor = FLinearColor(0.95f, 0.96f, 0.92f, 0.22f);
		R.Alignment = ENiagaraSpriteAlignment::VelocityAligned;
		return R;
	}

	FEmitterRecipe MakeWeatherRecipe(EMurimWeatherVfxKind Kind, int32 MaxParticles, bool bSecondaryRipples)
	{
		switch (Kind)
		{
			case EMurimWeatherVfxKind::Mist:
				return MakeMistRecipe(MaxParticles);
			case EMurimWeatherVfxKind::RainWithRipples:
				return MakeRainRecipe(MaxParticles, bSecondaryRipples);
			case EMurimWeatherVfxKind::Snow:
				return MakeSnowRecipe(MaxParticles);
			case EMurimWeatherVfxKind::BlossomPetals2x2SubUV:
				return MakeBlossomPetalsRecipe(MaxParticles);
			case EMurimWeatherVfxKind::SunlitMotes:
				return MakeSunlitMotesRecipe(MaxParticles);
			case EMurimWeatherVfxKind::Fireflies:
				return MakeFirefliesRecipe(MaxParticles);
			case EMurimWeatherVfxKind::WindGustStreaks:
				return MakeWindGustStreaksRecipe(MaxParticles);
			case EMurimWeatherVfxKind::AutumnLeaves2x2SubUV:
			default:
				return MakeLeavesRecipe(MaxParticles);
		}
	}
}

UNiagaraSystem* UMurimVfxBuilderLibrary::BuildWeatherNiagaraSystem(
	const FString& PackagePath,
	const FString& SystemKind,
	UMaterialInterface* PrimaryMaterial,
	UMaterialInterface* SecondaryMaterial,
	int32 MaxParticles)
{
	const EMurimWeatherVfxKind Kind = ParseVfxKind(SystemKind);
	if (Kind == EMurimWeatherVfxKind::Invalid)
	{
		UE_LOG(LogMurimVfxBuilder, Error, TEXT("Unsupported SystemKind '%s'."), *SystemKind);
		return nullptr;
	}

	FString PkgName;
	UNiagaraSystem* System = CreateFreshSystemPackage(PackagePath, PkgName);
	UNiagaraEmitter* MinimalTemplate = LoadMinimalTemplateEmitter();
	if (!System || !MinimalTemplate)
	{
		return nullptr;
	}

	const int32 ClampedMax = FMath::Clamp(MaxParticles, 16, 12000);
	{
		TUniquePtr<FNiagaraExternalEditContext> ContextPtr = MakeUnique<FNiagaraExternalEditContext>(System);
		RegisterMurimUserParameters(System, *ContextPtr);

		if (Kind == EMurimWeatherVfxKind::RainWithRipples)
		{
			const int32 StreakCap = FMath::Max(8, (ClampedMax * 3) / 4);
			const int32 RippleCap = FMath::Max(8, ClampedMax - StreakCap);
			BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, StreakCap, false), PrimaryMaterial, ContextPtr);
			BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, RippleCap, true), SecondaryMaterial ? SecondaryMaterial : PrimaryMaterial, ContextPtr);
		}
		else
		{
			BuildEmitterFromRecipe(System, MinimalTemplate, MakeWeatherRecipe(Kind, ClampedMax, false), PrimaryMaterial, ContextPtr);
		}

		for (const FText& Err : ContextPtr->Errors)
		{
			UE_LOG(LogMurimVfxBuilder, Warning, TEXT("Niagara edit context issue on '%s': %s"), *PkgName, *Err.ToString());
		}
	}

	System->RequestCompile(true);
	System->WaitForCompilationComplete(false, false);
	System->MarkPackageDirty();
	if (GEditor && PkgName.StartsWith(TEXT("/Game/")))
	{
		UEditorLoadingAndSavingUtils::SavePackages({System->GetOutermost()}, /*bOnlyDirty=*/false);
	}
	return System;
}
